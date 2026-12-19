from datetime import date
from decimal import Decimal

from django.db.models import Sum
from ninja import Router, Schema
from ninja.errors import HttpError

from annual_targets.models import MemberAnnualTarget
from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contribution_weeks.querysets import current_week_first
from contributions.models import Contribution
from financial_years.models import FinancialYear
from members.models import Member
from web.access import REPORT_ACCESS_ROLES, scope_queryset_to_church, workspace_church_id

router = Router(tags=["Reports"])


class Error(Schema):
    """A report request rejected by the application."""

    detail: str


class Option(Schema):
    """One scoped report filter choice."""

    id: int
    label: str


class Performance(Schema):
    """Category target and contribution totals."""

    id: int
    category: str
    target: Decimal
    contributed: Decimal
    remaining: Decimal
    completion: Decimal


class Summary(Schema):
    """Category summary and permitted filter options."""

    churches: list[Option]
    years: list[Option]
    categories: list[Option]
    items: list[Performance]


class StatementMember(Schema):
    """Member details appearing on a statement."""

    name: str
    bahasha_number: str
    phone: str
    church: str
    jumuiya: str | None


class StatementTarget(Performance):
    """One target on the member's statement."""

    year: int


class StatementContribution(Schema):
    """One posted transaction on the member's statement."""

    id: int
    date: date
    year: int
    week: int
    category: str
    amount: Decimal
    source: str


class Statement(Schema):
    """The full selected statement for browser display and printing."""

    members: list[Option]
    member: StatementMember | None
    targets: list[StatementTarget]
    contributions: list[StatementContribution]
    opening: Decimal
    total: Decimal


class Week(Schema):
    """The selected reporting week."""

    church: str
    year: int
    number: int
    sunday: date


class Collection(Schema):
    """Posted collections for one category in the selected week."""

    id: int
    category: str
    amount: Decimal


class Weekly(Schema):
    """The selected week's collection and ordered week options."""

    weeks: list[Option]
    week: Week | None
    items: list[Collection]
    total: Decimal


ERRORS = {401: Error, 403: Error, 404: Error}


def require_reports(actor):
    """Match the report page's Django role policy."""
    if not (actor.is_superuser or actor.system_roles & REPORT_ACCESS_ROLES):
        raise HttpError(403, "You do not have permission to view reports.")


def selected_record(queryset, value):
    """Resolve a bounded filter ID only from its authorized choices."""
    if not value:
        return None
    if not value.isascii() or not value.isdecimal() or len(value) >= 19:
        raise HttpError(404, "Report selection not found.")
    record = queryset.filter(pk=value).first()
    if record is None:
        raise HttpError(404, "Report selection not found.")
    return record


@router.get("/summary/", response={200: Summary, **ERRORS})
def report_summary(request, church: str = "", financial_year: str = "", category: str = ""):
    """Aggregate authorized targets, contributions, and balances by category."""
    actor = request.user
    require_reports(actor)
    church_choices = Church.objects.filter(is_active=True).order_by("church_name", "pk")
    all_churches = actor.is_superuser and not workspace_church_id(actor)
    selected_church = selected_record(church_choices, church) if all_churches else None
    years = scope_queryset_to_church(FinancialYear.objects.select_related("church"), actor)
    categories = scope_queryset_to_church(ContributionCategory.objects.select_related("church"), actor)
    targets = scope_queryset_to_church(MemberAnnualTarget.objects.all(), actor)
    if selected_church is not None:
        years = years.filter(church=selected_church)
        categories = categories.filter(church=selected_church)
        targets = targets.filter(church=selected_church)
    year = selected_record(years, financial_year)
    selected_category = selected_record(categories, category)
    if year:
        targets = targets.filter(financial_year=year)
    if selected_category:
        targets = targets.filter(category=selected_category)
    rows = targets.values("category_id", "category__name").annotate(
        target=Sum("target_amount"), contributed=Sum("contributed_amount"), remaining=Sum("remaining_amount"),
    ).order_by("category__name", "category_id")
    return {
        "churches": [{"id": row.pk, "label": row.church_name} for row in church_choices] if all_churches else [],
        "years": [{"id": row.pk, "label": str(row) if all_churches else str(row.year)} for row in years.order_by("-year", "pk")],
        "categories": [{"id": row.pk, "label": f"{row.name} · {row.church.church_name}" if all_churches else row.name}
                       for row in categories.order_by("name", "pk")],
        "items": [{"id": row["category_id"], "category": row["category__name"], "target": row["target"],
                   "contributed": row["contributed"], "remaining": row["remaining"],
                   "completion": round(row["contributed"] * 100 / row["target"], 2) if row["target"] else 0} for row in rows],
    }


@router.get("/member-statement/", response={200: Statement, **ERRORS})
def report_member_statement(request, member: str = ""):
    """Return a scoped member's targets and complete posted history."""
    actor = request.user
    require_reports(actor)
    members = scope_queryset_to_church(Member.objects.select_related("user", "church", "jumuiya"), actor)
    chosen = selected_record(members, member)
    data = {"members": [{"id": row.pk, "label": str(row)} for row in members.order_by("user__full_name", "pk")],
            "member": None, "targets": [], "contributions": [], "opening": 0, "total": 0}
    if not chosen:
        return data
    targets = MemberAnnualTarget.objects.filter(member=chosen, church=chosen.church_id).select_related("category", "financial_year")
    contributions = Contribution.objects.filter(member=chosen, church=chosen.church_id, status="POSTED").select_related(
        "category", "financial_year", "contribution_week",
    ).order_by("-contribution_date", "-pk")
    opening = targets.aggregate(total=Sum("opening_amount", default=0))["total"]
    data.update(
        member={"name": chosen.user.full_name, "bahasha_number": chosen.bahasha_number, "phone": chosen.user.phone_number,
                "church": chosen.church.church_name, "jumuiya": chosen.jumuiya.name if chosen.jumuiya else None},
        targets=[{"id": row.pk, "year": row.financial_year.year, "category": row.category.name,
                  "target": row.target_amount, "contributed": row.contributed_amount, "remaining": row.remaining_amount,
                  "completion": row.completion_percentage} for row in targets.order_by("-financial_year__year", "category__name", "pk")],
        contributions=[{"id": row.pk, "date": row.contribution_date, "year": row.financial_year.year,
                        "week": row.contribution_week.week_number, "category": row.category.name, "amount": row.amount,
                        "source": row.get_source_display()} for row in contributions],
        opening=opening,
        total=opening + contributions.aggregate(total=Sum("amount", default=0))["total"],
    )
    return data


@router.get("/weekly-collection/", response={200: Weekly, **ERRORS})
def report_weekly_collection(request, week: str = ""):
    """Summarize posted collections for an authorized contribution week."""
    actor = request.user
    require_reports(actor)
    weeks = current_week_first(scope_queryset_to_church(ContributionWeek.objects.select_related("church", "financial_year"), actor))
    chosen = selected_record(weeks, week)
    data = {"weeks": [{"id": row.pk, "label": str(row)} for row in weeks], "week": None, "items": [], "total": 0}
    if not chosen:
        return data
    rows = Contribution.objects.filter(contribution_week=chosen, church=chosen.church_id, status="POSTED").values(
        "category_id", "category__name",
    ).annotate(amount=Sum("amount")).order_by("category__name", "category_id")
    items = [{"id": row["category_id"], "category": row["category__name"], "amount": row["amount"]} for row in rows]
    return {**data, "week": {"church": chosen.church.church_name, "year": chosen.financial_year.year,
                            "number": chosen.week_number, "sunday": chosen.sunday_date},
            "items": items, "total": sum(row["amount"] for row in items)}
