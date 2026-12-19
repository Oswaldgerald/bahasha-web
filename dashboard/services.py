from django.db.models import Count, Q, Sum

from annual_targets.models import MemberAnnualTarget
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contributions.models import Contribution
from excel_uploads.models import ExcelUpload
from financial_years.models import FinancialYear
from financial_years.querysets import reporting_years
from members.models import Member
from web.access import scope_queryset_to_church

RECENT_LIMIT = 5
PERCENT = 100


def completion(contributed, target):
    """Return target progress as a percentage, or zero without a target."""

    return round(contributed / target * PERCENT, 2) if target > 0 else 0


def period_data(user, periods):
    """Describe the reporting period behind the dashboard's financial figures."""

    weeks = scope_queryset_to_church(ContributionWeek.objects.all(), user).filter(
        is_active=True, financial_year__in=periods,
    )
    churches = scope_queryset_to_church(
        Church.objects.filter(is_active=True), user, church_field="pk",
    )
    return {
        "active_years": sorted({period.year for period in periods}, reverse=True),
        "active_weeks": list(
            weeks.order_by("-sunday_date", "week_number")
            .values("week_number", "sunday_date").distinct()
        ),
        "churches_without_year": churches.exclude(
            pk__in=[period.church_id for period in periods]
        ).count(),
    }


def financial_data(targets, contributions):
    """Total one reporting period's targets, openings, and posted contributions."""

    pledged = targets.aggregate(
        target=Sum("target_amount", default=0), opening=Sum("opening_amount", default=0),
    )
    posted = contributions.aggregate(amount=Sum("amount", default=0), count=Count("pk"))
    contributed = pledged["opening"] + posted["amount"]
    return {
        "total_contributions": posted["count"],
        "total_contributed": contributed,
        "total_opening": pledged["opening"],
        "total_target": pledged["target"],
        "overall_completion": completion(contributed, pledged["target"]),
    }


def category_performance(targets):
    """Compare contributed amounts with targets for each category name."""

    rows = targets.values("category__name").annotate(
        total_target=Sum("target_amount"),
        total_contributed=Sum("contributed_amount"),
        total_remaining=Sum("remaining_amount"),
    ).order_by("category__name")
    return [
        {
            "category": row["category__name"],
            "total_target": row["total_target"],
            "total_contributed": row["total_contributed"],
            "total_remaining": row["total_remaining"],
            "completion_percentage": completion(row["total_contributed"], row["total_target"]),
        }
        for row in rows
    ]


def member_data(user):
    """Count the workspace's churches and members by approval state."""

    churches = scope_queryset_to_church(Church.objects.all(), user, church_field="pk")
    members = scope_queryset_to_church(Member.objects.all(), user).aggregate(
        total_members=Count("pk"),
        approved_members=Count("pk", filter=Q(approval_status="APPROVED")),
        pending_members=Count("pk", filter=Q(approval_status="PENDING")),
    )
    return {"total_churches": churches.count(), **members}


def upload_data(user, include_uploads):
    """Summarize workspace uploads, or return empty values without access."""

    uploads = scope_queryset_to_church(ExcelUpload.objects.all(), user)
    if not include_uploads:
        uploads = uploads.none()
    counts = uploads.aggregate(
        total_uploads=Count("pk"),
        pending_uploads=Count("pk", filter=Q(status="PENDING_VALIDATION")),
        failed_uploads=Count("pk", filter=Q(status="FAILED")),
    )
    recent = uploads.order_by("-uploaded_at", "-pk")[:RECENT_LIMIT]
    return {
        **counts,
        "recent_uploads": [
            {"file_name": upload.file_name, "uploaded_at": upload.uploaded_at,
             "status": upload.get_status_display()}
            for upload in recent
        ],
    }


def recent_contributions(contributions):
    """List the latest posted contributions without member identifiers."""

    rows = contributions.select_related("category").order_by("-created_at", "-pk")
    return [
        {"category": row.category.name, "contribution_date": row.contribution_date,
         "amount": row.amount}
        for row in rows[:RECENT_LIMIT]
    ]


def dashboard_data(user, *, include_uploads):
    """Build church-scoped dashboard data.

    Financial figures cover each church's active year. Member counts and recent
    activity cover the whole workspace.
    """

    years = scope_queryset_to_church(FinancialYear.objects.all(), user)
    periods = list(reporting_years(years))
    posted = scope_queryset_to_church(Contribution.objects.all(), user).filter(status="POSTED")
    targets = scope_queryset_to_church(MemberAnnualTarget.objects.all(), user).filter(
        financial_year__in=periods,
    )
    return {
        **member_data(user),
        **period_data(user, periods),
        **financial_data(targets, posted.filter(financial_year__in=periods)),
        **upload_data(user, include_uploads),
        "category_performance": category_performance(targets),
        "recent_contributions": recent_contributions(posted),
    }
