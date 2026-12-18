from django import forms
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import Http404, HttpResponse
from django.urls import reverse
from ninja import File, Schema, UploadedFile
from ninja.errors import HttpError

from audit_logs.services import create_audit_log
from members.access import can_exchange_member_csv, manageable_member_for_user, member_queryset_for_user
from members.csv_io import (
    MAX_MEMBER_CSV_ROWS, MEMBER_CSV_HEADERS, REQUIRED_MEMBER_CSV_HEADERS,
    MemberCsvError, MemberCsvImportError, import_members_csv, write_members_csv,
)
from members.forms import MemberCreateForm, MemberCsvUploadForm, MemberEditForm
from members.web_api import MemberError, require_member_access, router
from web.access import workspace_church_id
from web.context_processors import current_workspace

class FieldSpec(Schema):
    """Expose the presentation constraints of a validated Django form field."""

    kind: str
    required: bool
    disabled: bool
    max_length: int | None
    value: str | bool | list[str]
    choices: list[tuple[str, str]]


class Editor(Schema):
    """Describe the editor fields, options, and allowed navigation."""

    fields: dict[str, FieldSpec]
    name: str
    picture_url: str | None
    cancel_url: str
    groups_url: str


class Saved(Schema):
    """Identify the saved member and the page to open afterward."""

    id: int
    redirect: str


class CsvIssue(Schema):
    """Describe why a particular import row could not be saved."""

    row: int
    member: str
    messages: list[str]


class FormErrors(Schema):
    """Return actionable field and CSV row errors."""

    errors: dict[str, list[str]]
    rows: list[CsvIssue] = []


class CsvConfig(Schema):
    """Publish the import template and its validation limits."""

    columns: list[str]
    required_columns: list[str]
    max_rows: int
    template_url: str
    directory_url: str


class CsvResult(Schema):
    """Report the number of members committed by an import."""

    imported_count: int
    redirect: str


def editable_member(actor, member_id, *, lock=False):
    """Apply member scope and protected-account rules to an editor request."""
    require_member_access(actor)
    try:
        return manageable_member_for_user(actor, member_id, lock=lock)
    except Http404 as exc:
        raise HttpError(404, "Member not found.") from exc
    except PermissionDenied as exc:
        raise HttpError(403, str(exc)) from exc


def form_spec(form, name, field):
    """Serialize widget type, options, and initial value without credentials."""
    widget = field.widget
    value = form[name].value()
    if isinstance(widget, forms.FileInput):
        kind, value = "file", ""
    elif isinstance(widget, forms.PasswordInput):
        kind, value = "password", ""
    elif isinstance(widget, forms.CheckboxInput):
        kind, value = "checkbox", bool(value)
    elif isinstance(widget, forms.SelectMultiple):
        kind, value = "multiple", [str(item) for item in value or []]
    elif isinstance(widget, forms.Select):
        kind = "select"
        if isinstance(field, forms.NullBooleanField):
            value = {True: "true", False: "false"}.get(value, "unknown")
    elif isinstance(widget, forms.Textarea):
        kind = "textarea"
    else:
        kind = widget.attrs.get("type", widget.input_type)
    return {
        "kind": kind, "required": field.required, "disabled": field.disabled,
        "max_length": getattr(field, "max_length", None),
        "value": value if isinstance(value, (bool, list)) else str(value if value is not None else ""),
        "choices": [(str(key), str(label)) for key, label in getattr(widget, "choices", [])],
    }


def editor_payload(actor, member=None, church=None):
    """Build a scoped form configuration, including dependent choices."""
    form = MemberEditForm(member=member, request_user=actor) if member else MemberCreateForm(request_user=actor)
    if church is not None and not form.fields["church"].disabled:
        options_form = type(form)({"church": church}, member=member, request_user=actor)
        for name in ("jumuiya", "church_groups"):
            form.fields[name].queryset = options_form.fields[name].queryset
    return {
        "fields": {name: form_spec(form, name, field) for name, field in form.fields.items()},
        "name": member.user.full_name if member else "",
        "picture_url": reverse("web_member_profile_picture", args=[member.pk])
        if member and member.user.profile_picture else None,
        "cancel_url": reverse("web_member_detail", args=[member.pk]) if member else reverse("web_members"),
        "groups_url": reverse("web_church_groups"),
    }


def error_payload(form):
    """Flatten Django validation errors for display next to React fields."""
    return {"errors": {name: list(messages) for name, messages in form.errors.items()}}


def multipart_schema(form_type):
    """Document the multipart fields consumed by the Django form."""
    fields = {
        name: (
            {"type": "string", "format": "binary"} if isinstance(field, forms.FileField)
            else {"type": "array", "items": {"type": "string"}} if isinstance(field, forms.MultipleChoiceField)
            else {"type": "string"}
        )
        for name, field in form_type.base_fields.items()
    }
    return {"requestBody": {"required": True, "content": {
        "multipart/form-data": {"schema": {"type": "object", "properties": fields}},
    }}}


@router.get("/form/", response={200: Editor, 401: MemberError, 403: MemberError})
def member_create_options(request, church: str | None = None):
    """Return Add Member fields with optional church-dependent choices."""
    require_member_access(request.user)
    return editor_payload(request.user, church=church)


@router.get("/{member_id}/form/", response={200: Editor, 401: MemberError, 403: MemberError, 404: MemberError})
def member_edit_options(request, member_id: int, church: str | None = None):
    """Return Edit Member values and the scoped relationship options."""
    return editor_payload(request.user, editable_member(request.user, member_id), church)


def save_form(request, member=None):
    """Validate, save, and audit one multipart staff submission."""
    kwargs = {"request_user": request.user}
    if member:
        form = MemberEditForm(request.POST, request.FILES, member=member, **kwargs)
    else:
        form = MemberCreateForm(request.POST, request.FILES, **kwargs)
    if not form.is_valid():
        return 422, error_payload(form)
    try:
        with transaction.atomic():
            saved = form.save()
            action = "MEMBER_UPDATED" if member else "MEMBER_CREATED"
            verb = "Updated" if member else "Created"
            create_audit_log(
                user=request.user, church=saved.church, action=action,
                description=f"{verb} member {saved.user.full_name}.",
                entity_type="Member", entity_id=saved.pk, request=request,
            )
    except ValidationError as exc:
        for field, messages in getattr(exc, "message_dict", {"__all__": exc.messages}).items():
            form.add_error(field if field in form.fields else None, messages)
        return 422, error_payload(form)
    except IntegrityError:
        return 409, {"detail": "A matching member or account already exists."}
    return (200 if member else 201), {
        "id": saved.pk, "redirect": reverse("web_member_detail", args=[saved.pk]),
    }


@router.post("/", response={201: Saved, 401: MemberError, 403: MemberError, 409: MemberError, 422: FormErrors},
             openapi_extra=multipart_schema(MemberCreateForm))
def member_create(request):
    """Create a member from the multipart editor, including an optional photo."""
    require_member_access(request.user)
    return save_form(request)


@router.post("/{int:member_id}/", response={200: Saved, 401: MemberError, 403: MemberError, 404: MemberError, 409: MemberError, 422: FormErrors},
             openapi_extra=multipart_schema(MemberEditForm))
@transaction.atomic
def member_update(request, member_id: int):
    """Update a scoped member with optional photo replacement or removal."""
    return save_form(request, editable_member(request.user, member_id, lock=True))


def require_csv_access(actor):
    """Match the existing member CSV privilege boundary."""
    require_member_access(actor)
    if not can_exchange_member_csv(actor):
        raise HttpError(403, "You do not have permission to exchange member data.")


@router.get("/csv/", response={200: CsvConfig, 401: MemberError, 403: MemberError})
def member_csv_options(request):
    """Return canonical CSV columns and template download URL."""
    require_csv_access(request.user)
    required = REQUIRED_MEMBER_CSV_HEADERS | ({"church_code"} if not workspace_church_id(request.user) else set())
    return {
        "columns": MEMBER_CSV_HEADERS, "required_columns": sorted(required),
        "max_rows": MAX_MEMBER_CSV_ROWS,
        "template_url": reverse("web-api-v1:member_csv_template_download"),
        "directory_url": reverse("web_members"),
    }


@router.post("/csv/", response={201: CsvResult, 401: MemberError, 403: MemberError, 422: FormErrors})
@transaction.atomic
def member_csv_upload(request, file: File[UploadedFile] = None):
    """Import all CSV rows in one transaction, or report every invalid row."""
    require_csv_access(request.user)
    form = MemberCsvUploadForm(request.POST, request.FILES)
    if not form.is_valid():
        return 422, error_payload(form)
    try:
        result = import_members_csv(form.cleaned_data["file"], request.user)
    except MemberCsvImportError as exc:
        return 422, {"errors": {}, "rows": exc.errors}
    except MemberCsvError as exc:
        return 422, {"errors": {"file": [str(exc)]}}
    create_audit_log(
        user=request.user, church=current_workspace(request),
        action="OTHER", description=f"Imported {result.imported_count} members from CSV.",
        entity_type="Member CSV Import", request=request,
    )
    return 201, {"imported_count": result.imported_count, "redirect": reverse("web_members")}


def csv_download(members, filename):
    """Generate the same spreadsheet-safe download for browser and API URLs."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("\ufeff")
    write_members_csv(response, members)
    return response


CSV_DOWNLOAD = {"responses": {"200": {"content": {"text/csv": {"schema": {"type": "string"}}}}}}


@router.get("/csv/template/", openapi_extra=CSV_DOWNLOAD)
def member_csv_template_download(request):
    """Download a CSV containing the canonical member headers."""
    require_csv_access(request.user)
    return csv_download([], "member-import-template.csv")


@router.get("/csv/export/", openapi_extra=CSV_DOWNLOAD)
def member_csv_export_download(request):
    """Download the member records visible in the current workspace."""
    require_csv_access(request.user)
    members = member_queryset_for_user(request.user).order_by("user__full_name", "pk")
    return csv_download(members, "bahasha-members.csv")
