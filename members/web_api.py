from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import Http404
from django.urls import reverse
from ninja import Router, Schema
from ninja.errors import HttpError

from annual_targets.models import MemberAnnualTarget
from contributions.models import Contribution
from members.access import can_exchange_member_csv, can_manage_member_account, member_queryset_for_user
from members.forms import PROFILE_FIELDS
from members.models import Member
from members.services import MemberAlreadyReviewed, review_member
from web.access import FINANCE_MANAGEMENT_ROLES, MEMBER_MANAGEMENT_ROLES, scope_queryset_to_church

router = Router(tags=["Washarika"])


class MemberRow(Schema):
    """Directory fields and links to permitted actions."""

    id: int
    name: str
    username: str
    phone: str
    church: str
    jumuiya: str | None
    bahasha_number: str
    approval_status: str
    approval_label: str
    is_active: bool
    submitted_at: datetime
    detail_url: str
    edit_url: str | None
    review_url: str | None
    application_code_url: str | None


class Directory(Schema):
    """One page of members with workspace totals."""

    items: list[MemberRow]
    count: int
    page: int
    pages: int
    start: int
    end: int
    summary: dict[str, int]
    links: dict[str, str]


class Review(Schema):
    """Decision for a pending application."""

    decision: Literal["approve", "reject"]


class ReviewResult(Schema):
    """The committed application state."""

    approval_status: str


class MemberError(Schema):
    """A member workflow error returned to the browser."""

    detail: str


def require_member_access(user):
    """Check the same staff role gate as the legacy pages."""
    if not (user.is_superuser or user.system_roles & MEMBER_MANAGEMENT_ROLES):
        raise HttpError(403, "Member management access is required.")


def serialize_row(actor, member):
    """Return scoped identity and role-filtered action links."""
    user = member.user
    args = [member.pk]
    manageable = can_manage_member_account(actor, user)
    return {
        "id": member.pk, "name": user.full_name or user.username,
        "username": user.username, "phone": user.phone_number,
        "church": member.church.church_name,
        "jumuiya": member.jumuiya.name if member.jumuiya else None,
        "bahasha_number": member.bahasha_number, "approval_status": member.approval_status,
        "approval_label": member.get_approval_status_display(), "is_active": member.is_active,
        "submitted_at": member.created_at,
        "detail_url": reverse("web_member_detail", args=args),
        "edit_url": reverse("web_member_edit", args=args) if manageable else None,
        "review_url": reverse("web-api-v1:member_review", args=args)
        if manageable and member.approval_status == "PENDING" else None,
        "application_code_url": reverse("member_application_code", args=args)
        if manageable and member.approval_status == "PENDING" else None,
    }


def directory_data(actor, page, *, pending=False, q="", approval_status="", activity_status=""):
    """Filter and paginate the church-scoped queryset in a stable order."""
    require_member_access(actor)
    members = member_queryset_for_user(actor).prefetch_related(None)
    summary = members.aggregate(
        total=Count("pk"),
        approved=Count("pk", filter=Q(approval_status="APPROVED")),
        pending=Count("pk", filter=Q(approval_status="PENDING")),
        inactive=Count("pk", filter=Q(is_active=False)),
    )
    if pending:
        members = members.filter(approval_status="PENDING").order_by("-created_at", "-pk")
    else:
        members = members.order_by("user__full_name", "pk")
        if q := q.strip():
            members = members.filter(
                Q(user__full_name__icontains=q) | Q(user__phone_number__icontains=q)
                | Q(user__username__icontains=q) | Q(bahasha_number__icontains=q)
            )
        if approval_status in dict(Member.APPROVAL_STATUS):
            members = members.filter(approval_status=approval_status)
        if activity_status in {"active", "inactive"}:
            members = members.filter(is_active=activity_status == "active")
    result = Paginator(members, 20 if pending else 25).get_page(page)
    links = {
        "directory": reverse("web_members"), "approvals": reverse("web_member_approvals"),
        "create": reverse("web_member_create"),
    }
    if can_exchange_member_csv(actor):
        links.update(upload=reverse("web_member_csv_import"), export=reverse("web-api-v1:member_csv_export_download"))
    return {
        "items": [serialize_row(actor, member) for member in result],
        "count": result.paginator.count, "page": result.number, "pages": result.paginator.num_pages,
        "start": result.start_index(), "end": result.end_index(), "summary": summary, "links": links,
    }


@router.get("/", response={200: Directory, 401: MemberError, 403: MemberError})
def member_directory(request, q: str = "", approval_status: str = "", activity_status: str = "", page: str = "1"):
    """List scoped Washarika, with search and status filters."""
    return directory_data(request.user, page, q=q, approval_status=approval_status, activity_status=activity_status)


@router.get("/approvals/", response={200: Directory, 401: MemberError, 403: MemberError})
def member_approval_queue(request, page: str = "1"):
    """List only pending registrations, newest first."""
    return directory_data(request.user, page, pending=True)


@router.post("/{member_id}/review/", response={200: ReviewResult, 401: MemberError, 403: MemberError, 404: MemberError, 409: MemberError})
def member_review(request, member_id: int, payload: Review):
    """Approve or reject one pending registration and audit the decision."""
    require_member_access(request.user)
    try:
        member = review_member(request, member_id, approved=payload.decision == "approve")
    except Http404 as exc:
        raise HttpError(404, "Member not found.") from exc
    except PermissionDenied as exc:
        raise HttpError(403, str(exc)) from exc
    except MemberAlreadyReviewed as exc:
        raise HttpError(409, str(exc)) from exc
    return {"approval_status": member.approval_status}


class Pledge(Schema):
    """One annual financial target belonging to the member."""

    id: int
    category: str
    year: int
    target: Decimal
    contributed: Decimal
    remaining: Decimal
    completion: Decimal
    edit_url: str | None


class MemberContribution(Schema):
    """One recent posted transaction with an optional staff edit link."""

    id: int
    category: str
    date: date
    week: int
    amount: Decimal
    source: str
    edit_url: str | None


class MemberProfile(MemberRow):
    """Member profile, personal details, and scoped contribution history."""

    email: str
    gender: str | None
    marital_status: str | None
    demographics: str | None
    profile: dict[str, str | bool | None]
    groups: list[str]
    volunteer_groups: list[str]
    roles: list[str]
    picture_url: str | None
    approved_at: datetime | None
    contributed: Decimal
    opening_total: Decimal
    contribution_count: int
    target_total: Decimal
    target_remaining: Decimal
    targets: list[Pledge]
    contributions: list[MemberContribution]
    links: dict[str, str]


def group_names(groups):
    """Return display names, marking groups that are no longer active."""
    return [group.name + ("" if group.is_active else " (inactive)") for group in groups]


@router.get("/{int:member_id}/", response={200: MemberProfile, 401: MemberError, 403: MemberError, 404: MemberError})
def member_profile(request, member_id: int):
    """Return the scoped member, profile sections, targets, and posted history."""
    actor = request.user
    require_member_access(actor)
    member = member_queryset_for_user(actor).filter(pk=member_id).first()
    if member is None:
        raise HttpError(404, "Member not found.")
    finance = actor.is_superuser or bool(actor.system_roles & FINANCE_MANAGEMENT_ROLES)
    targets = scope_queryset_to_church(
        MemberAnnualTarget.objects.filter(member=member), actor,
    ).select_related("category", "financial_year")
    contributions = scope_queryset_to_church(
        Contribution.objects.filter(member=member, status="POSTED"), actor,
    ).select_related("category", "contribution_week")
    sums = targets.aggregate(
        target=Sum("target_amount"), remaining=Sum("remaining_amount"), opening=Sum("opening_amount", default=0),
    )
    totals = contributions.aggregate(amount=Sum("amount", default=0), count=Count("pk"))
    profile = {name: getattr(member, name) for name in PROFILE_FIELDS}
    links = {
        "directory": reverse("web_members"),
        "card": reverse("web_member_card", args=[member.pk]),
    }
    if finance:
        links["add_pledge"] = f'{reverse("web_annual_target_create")}?member={member.pk}'
    return {
        **serialize_row(actor, member),
        "email": member.user.email, "gender": member.get_gender_display(),
        "marital_status": member.get_marital_status_display(), "demographics": member.demographics,
        "profile": {key: value.isoformat() if isinstance(value, date) else value for key, value in profile.items()},
        "groups": group_names(member.church_groups.all()),
        "volunteer_groups": group_names(member.volunteer_groups.all()),
        "roles": member.user.system_role_labels,
        "picture_url": reverse("web_member_profile_picture", args=[member.pk]) if member.user.profile_picture else None,
        "approved_at": member.approved_at, "contributed": totals["amount"] + sums["opening"],
        "opening_total": sums["opening"],
        "contribution_count": totals["count"], "target_total": sums["target"] or 0,
        "target_remaining": sums["remaining"] or 0, "links": links,
        "targets": [{
            "id": row.pk, "category": row.category.name, "year": row.financial_year.year,
            "target": row.target_amount, "contributed": row.contributed_amount,
            "remaining": row.remaining_amount, "completion": row.completion_percentage,
            "edit_url": reverse("web_annual_target_edit", args=[row.pk]) if finance else None,
        } for row in targets.order_by("-financial_year__year", "category__name", "pk")],
        "contributions": [{
            "id": row.pk, "category": row.category.name, "date": row.contribution_date,
            "week": row.contribution_week.week_number, "amount": row.amount, "source": row.source,
            "edit_url": reverse("web_contribution_edit", args=[row.pk])
            if finance and row.source != "ONLINE_PAYMENT" else None,
        } for row in contributions.order_by("-contribution_date", "-created_at", "-pk")[:20]],
    }
