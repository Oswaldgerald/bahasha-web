from datetime import date

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

from contributions.forms import ContributionFilterForm
from contributions.models import Contribution
from contributions.services import contribution_target_key, save_manual_contribution
from web.access import FINANCE_MANAGEMENT_ROLES, scope_queryset_to_church
from web.form_specs import FieldSpec, error_payload, form_spec
from web.forms import ContributionForm
from web.pagination import paginate_queryset

router = Router(tags=["Contributions"])


class Error(Schema):
    """A rejected contribution or Excel request."""

    detail: str


class Errors(Schema):
    """Field validation errors from Django."""

    errors: dict[str, list[str]]


class Editor(Schema):
    """The scoped fields and cancel link for a contribution workflow."""

    fields: dict[str, FieldSpec]
    cancel_url: str


class Saved(Schema):
    """Destination after a successful write."""

    redirect: str


class Page(Schema):
    """Pagination common to contributions, uploads and validation rows."""

    page: int
    pages: int
    start: int
    end: int
    count: int


class Record(Schema):
    """A scoped contribution record with an optional edit link."""

    id: int
    member: str
    bahasha_number: str
    date: date
    week: int
    category: str
    amount: str
    source: str
    status: str
    status_label: str
    reference: str
    edit_url: str | None


class Records(Page):
    """One page of contributions and the available filter controls."""

    items: list[Record]
    fields: dict[str, FieldSpec]
    filter_errors: dict[str, list[str]]


class Input(Schema):
    """Contribution values; amount remains decimal text."""

    fields: dict[str, str | int | None]


READ_ERRORS = {401: Error, 403: Error, 404: Error}
WRITE_ERRORS = {**READ_ERRORS, 409: Error, 422: Errors}


def require_finance(actor):
    """Enforce the staff finance permission for every workspace request."""
    if not (actor.is_superuser or actor.system_roles & FINANCE_MANAGEMENT_ROLES):
        raise HttpError(403, "Contribution management access is required.")


def pagination(page):
    """Serialize a Django paginator page without materializing its records."""
    return {"page": page.number, "pages": page.paginator.num_pages,
            "start": page.start_index(), "end": page.end_index(), "count": page.paginator.count}


def records_url():
    """Return the unified workspace's contribution list."""
    return reverse("web_contributions") + "?tab=records"


def contribution_queryset(actor):
    """Limit contribution data to the current church workspace."""
    return scope_queryset_to_church(Contribution.objects.all(), actor)


def contribution_record(actor, pk, *, lock=False):
    """Look up an editable contribution without modifying settled mobile payments."""
    rows = contribution_queryset(actor)
    if lock:
        rows = rows.select_for_update()
    record = rows.filter(pk=pk).first()
    if record is None:
        raise HttpError(404, "Contribution not found.")
    if record.source == "ONLINE_PAYMENT":
        raise HttpError(409, "Online payments cannot be edited in the contribution workspace.")
    return record


def valid_id(value):
    """Allow only bounded decimal IDs in dependent option queries."""
    value = str(value)
    return value.isascii() and value.isdecimal() and len(value) < 19


def scoped_fields(form, *, church=None, year=None):
    """Constrain editor relationships to the selected church and financial year."""
    church_field = form.fields["church"]
    if not church_field.disabled:
        church_field.queryset = church_field.queryset.filter(is_active=True)
    church = form["church"].value() if church_field.disabled or church is None else church
    allowed = church_field.queryset.filter(pk=church) if valid_id(church) else church_field.queryset.none()
    for name in ("member", "financial_year", "contribution_week", "category", "selected_category"):
        if name in form.fields:
            form.fields[name].queryset = form.fields[name].queryset.filter(church__in=allowed)
    if year is None:
        year = form["financial_year"].value()
    if valid_id(year):
        form.fields["contribution_week"].queryset = form.fields["contribution_week"].queryset.filter(financial_year_id=year)
    instance = form.instance
    if not instance.pk:
        if "member" in form.fields:
            member = form.fields["member"]
            member.queryset = member.queryset.filter(is_active=True, approval_status="APPROVED").select_related("user")
        category = form.fields["category" if "category" in form.fields else "selected_category"]
        category.queryset = category.queryset.filter(is_active=True)
    return form


def contribution_form(actor, data=None, instance=None, church=None, year=None):
    """Prepare the existing manual-entry or correction form for React."""
    form = ContributionForm(data, request_user=actor, instance=instance)
    if instance is not None:
        form.fields["church"].disabled = True
        form.fields["church"].queryset = form.fields["church"].queryset.filter(pk=instance.church_id)
    return scoped_fields(form, church=church, year=year)


def editor(form):
    """Expose form options without including database objects or uploaded files."""
    return {"fields": {name: form_spec(form, name, field) for name, field in form.fields.items()},
            "cancel_url": records_url()}


@router.get("/", response={200: Records, **READ_ERRORS})
def contribution_records(request, q: str = "", financial_year: str = "", contribution_week: str = "",
                         category: str = "", status: str = "", contribution_page: str = "1"):
    """Filter recorded contributions by scoped week, year, category, status, and search."""
    actor = request.user
    require_finance(actor)
    form = ContributionFilterForm({"q": q[:120], "financial_year": financial_year, "contribution_week": contribution_week,
                                   "category": category, "status": status}, request_user=actor)
    rows = contribution_queryset(actor).select_related("member__user", "category", "contribution_week").order_by(
        "-contribution_date", "-created_at", "-pk",
    )
    errors = error_payload(form)["errors"]
    if errors:
        rows = rows.none()
    else:
        if query := form.cleaned_data["q"].strip():
            rows = rows.filter(Q(member__user__full_name__icontains=query) | Q(bahasha_number__icontains=query)
                               | Q(reference_number__icontains=query))
        for key in ("financial_year", "contribution_week", "category", "status"):
            if form.cleaned_data[key]:
                rows = rows.filter(**{key: form.cleaned_data[key]})
    page = paginate_queryset(request, rows, page_parameter="contribution_page")
    return {**pagination(page), "fields": editor(form)["fields"], "filter_errors": errors, "items": [{
        "id": item.pk, "member": item.member.user.full_name, "bahasha_number": item.bahasha_number,
        "date": item.contribution_date, "week": item.contribution_week.week_number, "category": item.category.name,
        "amount": str(item.amount), "source": item.get_source_display(), "status": item.status,
        "status_label": item.get_status_display(), "reference": item.reference_number,
        "edit_url": reverse("web_contribution_edit", args=[item.pk]) if item.source != "ONLINE_PAYMENT" else None,
    } for item in page]}


@router.get("/form/", response={200: Editor, **READ_ERRORS})
def contribution_create_form(request, church: str | None = None, year: str | None = None):
    """Return scoped options with active/current weeks first."""
    require_finance(request.user)
    return editor(contribution_form(request.user, church=church, year=year))


@router.get("/{int:pk}/form/", response={200: Editor, **READ_ERRORS, 409: Error})
def contribution_edit_form(request, pk: int, year: str | None = None):
    """Return the original values for an authorized editable contribution."""
    require_finance(request.user)
    item = contribution_record(request.user, pk)
    return editor(contribution_form(request.user, instance=item, year=year))


@transaction.atomic
def save_record(request, values, pk=None):
    """Validate and save a record with both affected target totals refreshed."""
    require_finance(request.user)
    item = contribution_record(request.user, pk, lock=True) if pk is not None else None
    previous = contribution_target_key(item) if item else None
    form = contribution_form(request.user, values, item)
    if not form.is_valid():
        return 422, error_payload(form)
    try:
        with transaction.atomic():
            save_manual_contribution(form, request.user, previous)
    except ValidationError as exc:
        for name, errors in getattr(exc, "message_dict", {"__all__": exc.messages}).items():
            form.add_error(name if name in form.fields else None, errors)
        return 422, error_payload(form)
    except IntegrityError:
        return 409, {"detail": "This contribution could not be saved due to a conflicting record."}
    return (201 if item is None else 200), {"redirect": records_url()}


@router.post("/", response={201: Saved, **WRITE_ERRORS})
def contribution_create(request, payload: Input):
    """Record a manual contribution with server-assigned metadata."""
    return save_record(request, payload.fields)


@router.post("/{int:pk}/", response={200: Saved, **WRITE_ERRORS})
def contribution_update(request, pk: int, payload: Input):
    """Update a contribution without bypassing period or ownership validation."""
    return save_record(request, payload.fields, pk)
