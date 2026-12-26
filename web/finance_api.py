from dataclasses import dataclass
from typing import Literal

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

from annual_targets.models import MemberAnnualTarget
from categories.forms import ContributionCategoryForm
from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contribution_weeks.querysets import current_week_first
from contribution_weeks.services import generate_weeks, lock_church_periods, set_week_availability
from financial_years.models import FinancialYear
from web.access import CHURCH_ADMIN_ROLES, FINANCE_MANAGEMENT_ROLES, scope_queryset_to_church
from web.finance_missing import MissingSetup, missing_setup
from web.form_specs import FieldSpec, error_payload, form_spec
from web.forms import ContributionWeekForm, FinancialYearForm, GenerateWeeksForm, MemberAnnualTargetForm
from web.pagination import paginate_queryset

router = Router(tags=["Finance Setup"])
Kind = Literal["categories", "financial-years", "weeks", "annual-targets"]


@dataclass(frozen=True)
class Setup:
    """Map each finance screen to its model, form, and browser routes."""

    model: type
    form: type
    routes: tuple[str, str, str]
    search: tuple[str, ...]


SETUPS = {
    "categories": Setup(ContributionCategory, ContributionCategoryForm,
                        ("web_categories", "web_category_create", "web_category_edit"),
                        ("name", "name_sw", "code", "key")),
    "financial-years": Setup(FinancialYear, FinancialYearForm,
                             ("web_financial_years", "web_financial_year_create", "web_financial_year_edit"),
                             ("year",)),
    "weeks": Setup(ContributionWeek, ContributionWeekForm,
                   ("web_contribution_weeks", "web_contribution_week_create", "web_contribution_week_edit"),
                   ("week_number", "financial_year__year")),
    "annual-targets": Setup(MemberAnnualTarget, MemberAnnualTargetForm,
                            ("web_annual_targets", "web_annual_target_create", "web_annual_target_edit"),
                            ("member__user__full_name", "member__bahasha_number", "category__name", "financial_year__year")),
}


class Error(Schema):
    """Describe a rejected finance setup request."""

    detail: str


class Errors(Schema):
    """Return Django validation messages by field."""

    errors: dict[str, list[str]]


class FormInput(Schema):
    """Carry named fields from the finance form; money is submitted as text."""

    fields: dict[str, str | bool | int | None]


class Editor(Schema):
    """Describe an editor, including server-calculated pledge periods."""

    fields: dict[str, FieldSpec]
    cancel_url: str
    sundays: dict[str, int] = {}
    missing: dict[str, MissingSetup] = {}


class Row(Schema):
    """One finance record and its authorized edit or week actions."""

    id: int
    name: str
    subtitle: str = ""
    church: str
    details: dict[str, str | int | bool | None]
    edit_url: str
    action_url: str | None = None


class Directory(Schema):
    """A filtered and paginated finance setup directory."""

    items: list[Row]
    page: int
    pages: int
    start: int
    end: int
    count: int
    create_url: str
    generate_url: str | None = None


class Saved(Schema):
    """The finance directory to return to after saving."""

    redirect: str


class WeekAction(Schema):
    """A permitted contribution-week state transition."""

    action: Literal["activate", "close"]


class Result(Schema):
    """A user-facing confirmation from a week operation."""

    message: str


READ_ERRORS = {401: Error, 403: Error, 404: Error}
WRITE_ERRORS = {**READ_ERRORS, 409: Error, 422: Errors}


def require_setup_access(actor, kind):
    """Apply the original category or finance role requirement."""
    roles = CHURCH_ADMIN_ROLES if kind == "categories" else FINANCE_MANAGEMENT_ROLES
    if not (actor.is_superuser or actor.system_roles & roles):
        raise HttpError(403, "You do not have permission to manage this finance setup.")


def setup_queryset(actor, kind):
    """Return all records of this kind that the workspace permits."""
    return scope_queryset_to_church(SETUPS[kind].model.objects.all(), actor)


def get_record(actor, kind, pk, *, lock=False):
    """Resolve the scoped record, with a row lock for writes when needed."""
    records = setup_queryset(actor, kind)
    if lock:
        records = records.select_for_update()
    instance = records.filter(pk=pk).first()
    if instance is None:
        raise HttpError(404, "Finance record not found.")
    return instance


def setup_form(actor, kind, data=None, instance=None, *, member=None, church=None, generate=False):
    """Reuse Django forms and restrict dependent choices to the selected church."""
    kwargs = {"request_user": actor}
    if generate:
        form = GenerateWeeksForm(data, **kwargs)
    else:
        if kind == "annual-targets":
            kwargs["member_id"] = member
        form = SETUPS[kind].form(data, instance=instance, **kwargs)
    field = form.fields["church"]
    if instance is not None:
        field.disabled = True
        field.queryset = Church.objects.filter(pk=instance.church_id)
    elif not field.disabled:
        field.queryset = field.queryset.filter(is_active=True)
    if field.disabled:
        selected = form["church"].value()
    elif data is not None:
        selected = data.get("church")
    else:
        selected = church if church is not None else form["church"].value()
    if selected not in (None, ""):
        selected = str(selected)
        valid_id = selected.isascii() and selected.isdecimal() and len(selected) < 19
        allowed = field.queryset.filter(pk=selected) if valid_id else field.queryset.none()
        for name in ("member", "financial_year", "category"):
            if name in form.fields:
                form.fields[name].queryset = form.fields[name].queryset.filter(church__in=allowed)
    elif not field.disabled:
        for name in ("member", "financial_year", "category"):
            if name in form.fields:
                form.fields[name].queryset = form.fields[name].queryset.none()
    return form


def editor_payload(form, kind, actor):
    """Publish scoped options and existing values for rendering."""
    return {
        "fields": {name: form_spec(form, name, field) for name, field in form.fields.items()},
        "cancel_url": reverse(SETUPS[kind].routes[0]),
        "sundays": form.pledge_preview_periods() if kind == "annual-targets" and not form.instance.pk else {},
        "missing": missing_setup(form, actor),
    }


def directory_row(kind, item):
    """Render display values while keeping financial amounts exact."""
    data = {"id": item.pk, "church": item.church.church_name,
            "edit_url": reverse(SETUPS[kind].routes[2], args=[item.pk])}
    if kind == "categories":
        data.update(name=item.name, subtitle=item.name_sw or item.key)
        details = {
            "frequency": item.get_frequency_display(), "key": item.key, "order": item.display_order,
            "color": item.theme_color, "icon": item.icon_key,
            "suggested": str(item.suggested_amount) if item.suggested_amount is not None else None,
            "active": item.is_active, "mobile": item.is_mobile_visible,
            "payment": item.allows_member_payment, "catch_up": item.allows_catch_up,
        }
    elif kind == "financial-years":
        data["name"] = str(item.year)
        details = {"start": item.start_date.isoformat(), "end": item.end_date.isoformat(), "active": item.is_active}
    elif kind == "weeks":
        data.update(name=f"Week {item.week_number}", action_url=reverse("web-api-v1:finance_week_action", args=[item.pk]))
        details = {"year": item.financial_year.year, "date": item.sunday_date.isoformat(),
                   "active": item.is_active, "closed": item.is_closed, "number": item.week_number,
                   "current": item.week_order_priority < 2}
    else:
        data.update(name=item.member.user.full_name or item.member.user.username, subtitle=item.member.bahasha_number)
        details = {"year": item.financial_year.year, "category": item.category.name,
                   "target": str(item.target_amount), "contributed": str(item.contributed_amount),
                   "remaining": str(item.remaining_amount), "completion": str(item.completion_percentage)}
    return {**data, "details": details}


@router.get("/{kind}/", response={200: Directory, **READ_ERRORS})
def finance_directory(request, kind: Kind, q: str = "", status: str = "", page: str = "1"):
    """List paginated finance records, prioritizing active/current weeks."""
    require_setup_access(request.user, kind)
    records = setup_queryset(request.user, kind).select_related("church")
    if kind == "categories":
        records = records.order_by("display_order", "name", "pk")
    elif kind == "financial-years":
        records = records.order_by("-year", "church__church_name", "pk")
    elif kind == "weeks":
        records = current_week_first(records.select_related("financial_year"))
    else:
        records = records.select_related("member__user", "category", "financial_year").order_by(
            "-financial_year__year", "member__user__full_name", "category__display_order", "pk",
        )
    if q := q.strip()[:120]:
        lookup = Q()
        for field in SETUPS[kind].search:
            lookup |= Q(**{field + "__icontains": q})
        records = records.filter(lookup)
    if kind != "annual-targets" and status in {"active", "inactive"}:
        records = records.filter(is_active=status == "active")
    if kind == "weeks" and status in {"open", "closed"}:
        records = records.filter(is_closed=status == "closed")
    result = paginate_queryset(request, records, per_page=12 if kind == "categories" else 20)
    return {"items": [directory_row(kind, row) for row in result], "page": result.number,
            "pages": result.paginator.num_pages, "count": result.paginator.count, "start": result.start_index(),
            "end": result.end_index(), "create_url": reverse(SETUPS[kind].routes[1]),
            "generate_url": reverse("web_contribution_week_generate") if kind == "weeks" else None}


@router.get("/{kind}/form/", response={200: Editor, **READ_ERRORS})
def finance_create_form(request, kind: Kind, church: str | None = None, member: str | None = None):
    """Return finance create options, including an optional scoped member prefill."""
    require_setup_access(request.user, kind)
    return editor_payload(setup_form(request.user, kind, church=church, member=member), kind, request.user)


@router.get("/{kind}/{int:pk}/form/", response={200: Editor, **READ_ERRORS})
def finance_edit_form(request, kind: Kind, pk: int):
    """Return an authorized finance record's form values."""
    require_setup_access(request.user, kind)
    instance = get_record(request.user, kind, pk)
    return editor_payload(setup_form(request.user, kind, instance=instance), kind, request.user)


@transaction.atomic
def save_setup(request, kind, data, pk=None):
    """Validate and persist finance setup, preserving related ownership."""
    actor = request.user
    require_setup_access(actor, kind)
    instance = get_record(actor, kind, pk) if pk is not None else None
    if instance is not None:
        if kind == "weeks":
            lock_church_periods(instance.church_id)
        instance = get_record(actor, kind, pk, lock=True)
    form = setup_form(actor, kind, data, instance)
    if not form.is_valid():
        return 422, error_payload(form)
    if kind == "weeks" and instance is None:
        lock_church_periods(form.cleaned_data["church"].pk)
    try:
        with transaction.atomic():
            form.save()
    except IntegrityError:
        return 409, {"detail": "A conflicting finance record already exists."}
    return (201 if pk is None else 200), {"redirect": reverse(SETUPS[kind].routes[0])}


@router.post("/{kind}/", response={201: Saved, **WRITE_ERRORS})
def finance_create(request, kind: Kind, payload: FormInput):
    """Create a category, financial year, week, or annual pledge."""
    return save_setup(request, kind, payload.fields)


@router.post("/{kind}/{int:pk}/", response={200: Saved, **WRITE_ERRORS})
def finance_update(request, kind: Kind, pk: int, payload: FormInput):
    """Update a scoped finance record through its Django form."""
    return save_setup(request, kind, payload.fields, pk)


@router.get("/weeks/generate/form/", response={200: Editor, **READ_ERRORS})
def finance_generate_form(request, church: str | None = None):
    """Return the scoped church and year options for week generation."""
    require_setup_access(request.user, "weeks")
    return editor_payload(setup_form(request.user, "weeks", church=church, generate=True), "weeks", request.user)


@router.post("/weeks/generate/", response={200: Result, **WRITE_ERRORS})
def finance_generate(request, payload: FormInput):
    """Generate only missing weekly periods in the chosen financial year."""
    require_setup_access(request.user, "weeks")
    form = setup_form(request.user, "weeks", payload.fields, generate=True)
    if not form.is_valid():
        return 422, error_payload(form)
    church, year = form.cleaned_data["church"], form.cleaned_data["financial_year"]
    count = generate_weeks(church, year)
    return {"message": f"{count} contribution weeks generated."}


@router.post("/weeks/{int:pk}/action/", response={200: Result, **WRITE_ERRORS})
@transaction.atomic
def finance_week_action(request, pk: int, payload: WeekAction):
    """Activate or close an authorized week with a per-church write lock."""
    require_setup_access(request.user, "weeks")
    week = get_record(request.user, "weeks", pk)
    lock_church_periods(week.church_id)
    week = get_record(request.user, "weeks", pk, lock=True)
    active = payload.action == "activate"
    set_week_availability(week, active=active)
    return {"message": f"Week {week.week_number} {'activated' if active else 'closed'}."}
