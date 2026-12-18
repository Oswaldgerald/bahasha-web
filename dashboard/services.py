from django.db.models import Sum

from annual_targets.models import MemberAnnualTarget
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contributions.models import Contribution
from excel_uploads.models import ExcelUpload
from financial_years.models import FinancialYear
from members.models import Member
from web.access import scope_queryset_to_church


def dashboard_data(user, *, include_uploads):
    """Build church-scoped dashboard totals and category performance data."""

    targets = scope_queryset_to_church(MemberAnnualTarget.objects.all(), user)
    contributions = scope_queryset_to_church(Contribution.objects.all(), user).filter(
        status="POSTED"
    )
    uploads = scope_queryset_to_church(ExcelUpload.objects.all(), user)
    if not include_uploads:
        uploads = uploads.none()
    members = scope_queryset_to_church(Member.objects.all(), user)
    years = scope_queryset_to_church(FinancialYear.objects.all(), user)
    weeks = scope_queryset_to_church(ContributionWeek.objects.all(), user)
    churches = scope_queryset_to_church(
        Church.objects.all(), user, church_field="pk"
    )
    total_target = (
        targets.aggregate(total=Sum("target_amount"))["total"] or 0
    )

    total_contributed = (
        contributions.aggregate(total=Sum("amount"))["total"]
        or 0
    )

    if total_target > 0:
        overall_completion = round((total_contributed / total_target) * 100, 2)
    else:
        overall_completion = 0
    category_performance = list(
        targets.values("category__name")
        .annotate(
            total_target=Sum("target_amount"),
            total_contributed=Sum("contributed_amount"),
            total_remaining=Sum("remaining_amount"),
        )
        .order_by("category__name")
    )
    for item in category_performance:
        item["category"] = item.pop("category__name")
        target = item["total_target"] or 0
        contributed = item["total_contributed"] or 0

        if target > 0:
            item["completion_percentage"] = round((contributed / target) * 100, 2)
        else:
            item["completion_percentage"] = 0

    return {
        "total_churches": churches.count(),
        "total_members": members.count(),
        "approved_members": members.filter(approval_status="APPROVED").count(),
        "pending_members": members.filter(approval_status="PENDING").count(),
        "total_contributions": contributions.count(),
        "total_contributed": total_contributed,
        "total_target": total_target,
        "overall_completion": overall_completion,
        "total_uploads": uploads.count(),
        "pending_uploads": uploads.filter(
            status="PENDING_VALIDATION"
        ).count(),
        "failed_uploads": uploads.filter(status="FAILED").count(),
        "active_year": years.filter(is_active=True).order_by("-year", "pk").values_list("year", flat=True).first(),
        "active_week": weeks.filter(is_active=True).order_by("-sunday_date", "pk").values(
            "week_number", "sunday_date"
        ).first(),
        "recent_uploads": [
            {"file_name": upload.file_name, "uploaded_at": upload.uploaded_at,
             "status": upload.get_status_display()}
            for upload in uploads.order_by("-uploaded_at", "-pk")[:5]
        ],
        "recent_contributions": [
            {"category": row.category.name, "contribution_date": row.contribution_date,
             "amount": row.amount}
            for row in contributions.select_related("category").order_by("-created_at", "-pk")[:5]
        ],
        "category_performance": category_performance,
    }
