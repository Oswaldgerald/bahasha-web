"""Read-only records that members may see about themselves.

Every endpoint resolves the member from the session and accepts no member or
record identifier, so a request cannot name another person's records.
"""

from datetime import date, datetime
from decimal import Decimal

from django.core.paginator import Paginator
from django.db.models import Count, Sum
from ninja import Router, Schema

from annual_targets.models import MemberAnnualTarget
from contributions.models import Contribution
from members.forms import PROFILE_FIELDS
from members.web_details import Error, own_member
from notifications.audience import notifications_for_member
from payments.models import PaymentIntent

router = Router(tags=["My Records"])
PAGE_SIZE = 20
ERRORS = {401: Error, 404: Error}


class Membership(Schema):
    """Personal, church, education, and residence details on file."""

    name: str
    username: str
    phone: str
    email: str
    church: str
    jumuiya: str | None
    bahasha_number: str
    approval_status: str
    approval_label: str
    is_active: bool
    submitted_at: datetime
    approved_at: datetime | None
    gender: str | None
    marital_status: str | None
    profile: dict[str, date | bool | str | None]
    groups: list[str]


class Page(Schema):
    """Position of the returned rows within all matching records."""

    count: int
    page: int
    pages: int
    start: int
    end: int


class OwnTarget(Schema):
    """Progress toward one annual target."""

    id: int
    year: int
    category: str
    target: Decimal
    contributed: Decimal
    remaining: Decimal
    completion: Decimal


class OwnContribution(Schema):
    """One contribution recorded for the member."""

    id: int
    date: date
    year: int
    week: int
    category: str
    amount: Decimal
    source: str
    status: str
    status_label: str
    reference: str
    remarks: str


class Contributions(Page):
    """Targets, totals, and one page of contributions."""

    years: list[int]
    year: int | None
    contributed: Decimal
    opening: Decimal
    posted_count: int
    target_total: Decimal
    target_remaining: Decimal
    targets: list[OwnTarget]
    items: list[OwnContribution]


class OwnPayment(Schema):
    """One mobile money payment without provider diagnostics."""

    id: int
    created_at: datetime
    category: str
    year: int
    weeks: list[int]
    amount: Decimal
    provider: str
    phone: str
    status: str
    status_label: str
    reference: str


class Payments(Page):
    """One page of mobile money payments."""

    items: list[OwnPayment]


class OwnMessage(Schema):
    """One message sent to the member's church or role."""

    id: int
    title: str
    message: str
    kind: str
    sent_at: datetime | None


class Messages(Page):
    """One page of church messages."""

    items: list[OwnMessage]


def page_payload(queryset, page, serialize):
    """Serialize one page, falling back to a valid page number."""
    result = Paginator(queryset, PAGE_SIZE).get_page(page)
    return {
        "items": [serialize(row) for row in result],
        "count": result.paginator.count, "page": result.number, "pages": result.paginator.num_pages,
        "start": result.start_index(), "end": result.end_index(),
    }


def target_payload(row):
    """Describe one annual target."""
    return {
        "id": row.pk, "year": row.financial_year.year, "category": row.category.name,
        "target": row.target_amount, "contributed": row.contributed_amount,
        "remaining": row.remaining_amount, "completion": row.completion_percentage,
    }


def contribution_payload(row):
    """Describe one contribution, leaving out the staff member who posted it."""
    return {
        "id": row.pk, "date": row.contribution_date, "year": row.financial_year.year,
        "week": row.contribution_week.week_number, "category": row.category.name,
        "amount": row.amount, "source": row.get_source_display(), "status": row.status,
        "status_label": row.get_status_display(), "reference": row.reference_number,
        "remarks": row.remarks or "",
    }


def payment_payload(row):
    """Describe one payment, leaving out provider codes and diagnostics."""
    weeks = [item.contribution_week for item in row.allocations.all() if item.contribution_week]
    return {
        "id": row.pk, "created_at": row.created_at, "category": row.category.name,
        "year": row.financial_year.year, "weeks": [week.week_number for week in weeks],
        "amount": row.amount, "provider": row.get_provider_display(), "phone": row.payer_phone_number,
        "status": row.status, "status_label": row.get_status_display(), "reference": row.reference,
    }


def message_payload(row):
    """Describe one message, leaving out its author and audience."""
    return {
        "id": row.pk, "title": row.title, "message": row.message,
        "kind": row.get_notification_type_display(), "sent_at": row.sent_at,
    }


def recorded_years(member):
    """List the years in which the member has targets or contributions."""
    years = set()
    for model in (MemberAnnualTarget, Contribution):
        rows = model.objects.filter(member=member).order_by()
        years.update(rows.values_list("financial_year__year", flat=True).distinct())
    return sorted(years, reverse=True)


def chosen_year(value, years):
    """Return the requested year only when the member has records in it."""
    return next((year for year in years if str(year) == value), None)


@router.get("/membership/", response={200: Membership, **ERRORS})
def my_membership(request):
    """Return the signed-in member's details, without staff-only notes."""
    member = own_member(request.user)
    user = member.user
    return {
        "name": user.full_name or user.username, "username": user.username,
        "phone": user.phone_number, "email": user.email,
        "church": member.church.church_name, "jumuiya": member.jumuiya.name if member.jumuiya else None,
        "bahasha_number": member.bahasha_number, "approval_status": member.approval_status,
        "approval_label": member.get_approval_status_display(), "is_active": member.is_active,
        "submitted_at": member.created_at, "approved_at": member.approved_at,
        "gender": member.get_gender_display(), "marital_status": member.get_marital_status_display(),
        "profile": {name: getattr(member, name) for name in PROFILE_FIELDS},
        "groups": [group.name for group in member.church_groups.order_by("name")],
    }


@router.get("/contributions/", response={200: Contributions, **ERRORS})
def my_contributions(request, year: str = "", page: str = "1"):
    """Return the signed-in member's targets, totals, and contributions."""
    member = own_member(request.user)
    years = recorded_years(member)
    selected = chosen_year(year, years)
    targets = MemberAnnualTarget.objects.filter(member=member)
    contributions = Contribution.objects.filter(member=member)
    if selected:
        targets = targets.filter(financial_year__year=selected)
        contributions = contributions.filter(financial_year__year=selected)
    sums = targets.aggregate(
        target=Sum("target_amount", default=0), remaining=Sum("remaining_amount", default=0),
        opening=Sum("opening_amount", default=0),
    )
    posted = contributions.filter(status="POSTED").aggregate(amount=Sum("amount", default=0), count=Count("pk"))
    rows = contributions.select_related("category", "financial_year", "contribution_week").order_by(
        "-contribution_date", "-created_at", "-pk",
    )
    return {
        **page_payload(rows, page, contribution_payload),
        "years": years, "year": selected,
        "contributed": posted["amount"] + sums["opening"], "opening": sums["opening"],
        "posted_count": posted["count"], "target_total": sums["target"], "target_remaining": sums["remaining"],
        "targets": [target_payload(row) for row in targets.select_related("category", "financial_year").order_by(
            "-financial_year__year", "category__name", "pk",
        )],
    }


@router.get("/payments/", response={200: Payments, **ERRORS})
def my_payments(request, page: str = "1"):
    """Return the signed-in member's mobile money payments, newest first."""
    rows = PaymentIntent.objects.filter(member=own_member(request.user)).select_related(
        "category", "financial_year",
    ).prefetch_related("allocations__contribution_week").order_by("-created_at", "-pk")
    return page_payload(rows, page, payment_payload)


@router.get("/messages/", response={200: Messages, **ERRORS})
def my_messages(request, page: str = "1"):
    """Return messages sent to the signed-in member's church and roles."""
    rows = notifications_for_member(own_member(request.user)).order_by("-sent_at", "-created_at", "-pk")
    return page_payload(rows, page, message_payload)
