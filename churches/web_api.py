from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

from churches.forms import ChurchGroupForm, ChurchWorkspaceForm
from churches.models import Church, ChurchGroup
from churches.services import create_church, set_workspace
from jumuiya.models import Jumuiya
from web.access import CHURCH_ADMIN_ROLES, MEMBER_MANAGEMENT_ROLES, scope_queryset_to_church
from web.form_specs import FieldSpec, error_payload, form_spec
from web.forms import ChurchForm, JumuiyaForm
from web.pagination import paginate_queryset

router = Router(tags=["Church Configuration"])


class Error(Schema):
    """Describe API permission, conflict, or lookup failures."""

    detail: str


class Errors(Schema):
    """Expose field validation errors from Django forms."""

    errors: dict[str, list[str]]


class ChurchInput(Schema):
    """Fields editable in Church Settings."""

    church_code: str
    church_name: str
    parish: str = ""
    district: str = ""
    location: str = ""
    is_active: bool = True


class GroupInput(Schema):
    """Fields editable for a church group."""

    church: int | None = None
    name: str
    kind: str
    description: str = ""
    is_active: bool = True


class JumuiyaInput(Schema):
    """Fields editable for a Jumuiya."""

    church: int | None = None
    name: str
    description: str = ""
    leader_name: str = ""
    is_active: bool = True


class WorkspaceInput(Schema):
    """An active church ID, or null for the default workspace."""

    church: int | None = None


class Saved(Schema):
    """Return the directory URL after a successful write."""

    redirect: str


class Editor(Schema):
    """Describe the fields allowed in a configuration form."""

    fields: dict[str, FieldSpec]
    cancel_url: str


class DirectoryRow(Schema):
    """A named record with display details and an edit destination."""

    id: int
    name: str
    caption: str = ""
    is_active: bool
    details: dict[str, str | int | None]
    edit_url: str


class WorkspacePicker(Schema):
    """Represent the current superuser workspace and available choices."""

    field: FieldSpec
    submit_url: str


class Directory(Schema):
    """Return a filtered page and the permitted directory actions."""

    items: list[DirectoryRow]
    page: int
    pages: int
    start: int
    end: int
    count: int
    create_url: str | None
    kind_choices: list[tuple[str, str]] = []
    workspace: WorkspacePicker | None = None


ROUTES = {
    "church": ("web_churches", "web_church_create", "web_church_edit"),
    "group": ("web_church_groups", "web_church_group_create", "web_church_group_edit"),
    "jumuiya": ("web_jumuiya", "web_jumuiya_create", "web_jumuiya_edit"),
}
READ_ERRORS = {401: Error, 403: Error, 404: Error}
WRITE_ERRORS = {**READ_ERRORS, 409: Error, 422: Errors}


def require_configuration_access(actor, kind, *, superuser_only=False):
    """Enforce the corresponding staff role on every operation."""
    roles = CHURCH_ADMIN_ROLES if kind == "church" else MEMBER_MANAGEMENT_ROLES
    if not actor.is_superuser and (superuser_only or not actor.system_roles & roles):
        raise HttpError(403, "You do not have permission to manage this configuration.")


def configuration_queryset(actor, kind):
    """Scope operational records while preserving the global church directory."""
    if kind == "church":
        churches = Church.objects.order_by("church_name", "pk")
        return churches if actor.is_superuser else churches.filter(pk=actor.church_id)
    if kind == "group":
        queryset = ChurchGroup.objects.select_related("church").order_by("church__church_name", "kind", "name", "pk")
    else:
        queryset = Jumuiya.objects.select_related("church").order_by("church__church_name", "name", "pk")
    return scope_queryset_to_church(queryset, actor)


def configuration_instance(actor, kind, pk, *, lock=False):
    """Resolve an authorized record, optionally taking a write lock."""
    queryset = configuration_queryset(actor, kind)
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    instance = queryset.filter(pk=pk).first()
    if instance is None:
        raise HttpError(404, "Record not found.")
    return instance


def configuration_form(actor, kind, instance=None, data=None):
    """Build the existing Django form for one configuration record."""
    if kind == "church":
        return ChurchForm(data, instance=instance)
    if kind == "group":
        return ChurchGroupForm(data, instance=instance, request_user=actor)
    form = JumuiyaForm(data, instance=instance, request_user=actor)
    field = form.fields["church"]
    if instance:
        # Moving a community would leave existing member links in the wrong church.
        field.disabled = True
        field.queryset = Church.objects.filter(pk=instance.church_id)
    elif not field.disabled:
        field.queryset = field.queryset.filter(is_active=True)
    return form


def configuration_editor(actor, kind, pk=None):
    """Return a scoped form configuration for adding or editing."""
    require_configuration_access(actor, kind, superuser_only=kind == "church" and pk is None)
    instance = configuration_instance(actor, kind, pk) if pk is not None else None
    form = configuration_form(actor, kind, instance)
    return {"fields": {key: form_spec(form, key, field) for key, field in form.fields.items()},
            "cancel_url": reverse(ROUTES[kind][0])}


@transaction.atomic
def save_configuration(actor, kind, data, pk=None):
    """Validate and persist a configuration record inside its authorized scope."""
    require_configuration_access(actor, kind, superuser_only=kind == "church" and pk is None)
    instance = configuration_instance(actor, kind, pk, lock=True) if pk is not None else None
    form = configuration_form(actor, kind, instance, data)
    if not form.is_valid():
        return 422, error_payload(form)
    try:
        with transaction.atomic():
            if kind == "church" and instance is None:
                create_church(form)
            else:
                form.save()
    except IntegrityError:
        return 409, {"detail": "A record with these details already exists."}
    return (201 if pk is None else 200), {"redirect": reverse(ROUTES[kind][0])}


def directory_row(kind, item):
    """Serialize a row for the matching configuration directory."""
    if kind == "church":
        name, caption = item.church_name, item.church_code
        details = {"parish": item.parish, "district": item.district, "location": item.location}
    else:
        name, caption = item.name, (item.description or "")[:80]
        details = {"church": item.church.church_name}
        if kind == "group":
            details.update(kind=item.get_kind_display(), members=item.member_count)
        else:
            details["leader"] = item.leader_name
    return {"id": item.pk, "name": name, "caption": caption, "details": details,
            "is_active": item.is_active, "edit_url": reverse(ROUTES[kind][2], args=[item.pk])}


def configuration_directory(request, kind, q, status, group_kind=""):
    """Serve filtered records, pagination, and a superuser-only workspace picker."""
    actor = request.user
    require_configuration_access(actor, kind)
    records = configuration_queryset(actor, kind)
    if q := q.strip()[:120]:
        if kind == "church":
            records = records.filter(Q(church_name__icontains=q) | Q(church_code__icontains=q))
        else:
            search = Q(name__icontains=q) | Q(description__icontains=q)
            if kind == "jumuiya":
                search |= Q(leader_name__icontains=q)
            records = records.filter(search)
    if status in {"active", "inactive"}:
        records = records.filter(is_active=status == "active")
    if kind == "group":
        if group_kind in ChurchGroup.Kind.values:
            records = records.filter(kind=group_kind)
        records = records.annotate(member_count=Count("members"))
    page = paginate_queryset(request, records)
    picker = None
    if kind == "church" and actor.is_superuser and not getattr(request, "single_church_workspace", False):
        form = ChurchWorkspaceForm(initial={"church": getattr(actor, "workspace_church_id", None)})
        picker = {"field": form_spec(form, "church", form.fields["church"]),
                  "submit_url": reverse("web-api-v1:configuration_workspace")}
    return {"items": [directory_row(kind, item) for item in page],
            "page": page.number, "pages": page.paginator.num_pages, "start": page.start_index(),
            "end": page.end_index(), "count": page.paginator.count,
            "create_url": reverse(ROUTES[kind][1]) if kind != "church" or actor.is_superuser else None,
            "kind_choices": ChurchGroup.Kind.choices if kind == "group" else [], "workspace": picker}


@router.get("/churches/", response={200: Directory, **READ_ERRORS})
def configuration_churches(request, q: str = "", status: str = "", page: str = "1"):
    """List visible church settings and the allowed workspace controls."""
    return configuration_directory(request, "church", q, status)


@router.get("/churches/form/", response={200: Editor, **READ_ERRORS})
def configuration_church_form(request):
    """Return the superuser Add Church form."""
    return configuration_editor(request.user, "church")


@router.get("/churches/{int:pk}/form/", response={200: Editor, **READ_ERRORS})
def configuration_church_edit_form(request, pk: int):
    """Return existing church settings for editing."""
    return configuration_editor(request.user, "church", pk)


@router.post("/churches/", response={201: Saved, **WRITE_ERRORS})
def configuration_church_create(request, payload: ChurchInput):
    """Create a church with its default contribution categories."""
    return save_configuration(request.user, "church", payload.model_dump())


@router.post("/churches/{int:pk}/", response={200: Saved, **WRITE_ERRORS})
def configuration_church_update(request, pk: int, payload: ChurchInput):
    """Update authorized church settings."""
    return save_configuration(request.user, "church", payload.model_dump(), pk)


@router.post("/workspace/", response={200: Saved, **WRITE_ERRORS})
def configuration_workspace(request, payload: WorkspaceInput):
    """Change the superuser's workspace without modifying account ownership."""
    require_configuration_access(request.user, "church", superuser_only=True)
    form = ChurchWorkspaceForm(payload.model_dump())
    if not form.is_valid():
        return 422, error_payload(form)
    set_workspace(request, form.cleaned_data["church"])
    return {"redirect": reverse("web_churches")}


@router.get("/groups/", response={200: Directory, **READ_ERRORS})
def configuration_groups(request, q: str = "", status: str = "", kind: str = "", page: str = "1"):
    """List groups scoped to the current workspace."""
    return configuration_directory(request, "group", q, status, kind)


@router.get("/groups/form/", response={200: Editor, **READ_ERRORS})
def configuration_group_form(request):
    """Return the Add Group form."""
    return configuration_editor(request.user, "group")


@router.get("/groups/{int:pk}/form/", response={200: Editor, **READ_ERRORS})
def configuration_group_edit_form(request, pk: int):
    """Return an authorized group for editing."""
    return configuration_editor(request.user, "group", pk)


@router.post("/groups/", response={201: Saved, **WRITE_ERRORS})
def configuration_group_create(request, payload: GroupInput):
    """Create a group without bypassing church inheritance."""
    return save_configuration(request.user, "group", payload.model_dump())


@router.post("/groups/{int:pk}/", response={200: Saved, **WRITE_ERRORS})
def configuration_group_update(request, pk: int, payload: GroupInput):
    """Update an authorized group, preserving its church."""
    return save_configuration(request.user, "group", payload.model_dump(), pk)


@router.get("/jumuiya/", response={200: Directory, **READ_ERRORS})
def configuration_jumuiya(request, q: str = "", status: str = "", page: str = "1"):
    """List Jumuiya scoped to the current workspace."""
    return configuration_directory(request, "jumuiya", q, status)


@router.get("/jumuiya/form/", response={200: Editor, **READ_ERRORS})
def configuration_jumuiya_form(request):
    """Return the Add Jumuiya form."""
    return configuration_editor(request.user, "jumuiya")


@router.get("/jumuiya/{int:pk}/form/", response={200: Editor, **READ_ERRORS})
def configuration_jumuiya_edit_form(request, pk: int):
    """Return an authorized Jumuiya for editing."""
    return configuration_editor(request.user, "jumuiya", pk)


@router.post("/jumuiya/", response={201: Saved, **WRITE_ERRORS})
def configuration_jumuiya_create(request, payload: JumuiyaInput):
    """Create a Jumuiya with the authorized church."""
    return save_configuration(request.user, "jumuiya", payload.model_dump())


@router.post("/jumuiya/{int:pk}/", response={200: Saved, **WRITE_ERRORS})
def configuration_jumuiya_update(request, pk: int, payload: JumuiyaInput):
    """Update a Jumuiya without moving it to a different church."""
    return save_configuration(request.user, "jumuiya", payload.model_dump(), pk)
