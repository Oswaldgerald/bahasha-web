from django.db import models
from django.db.models import Sum
from django.shortcuts import get_object_or_404
from django.shortcuts import render

from annual_targets.models import MemberAnnualTarget
from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contribution_weeks.querysets import current_week_first
from contributions.models import Contribution
from financial_years.models import FinancialYear
from members.models import Member
from web.access import report_access_required, scope_queryset_to_church, workspace_church_id


@report_access_required
def contribution_summary_report(request):
    """Aggregate targets, contributions, balances, and completion by category."""

    workspace_id = workspace_church_id(request.user)
    church_id = str(workspace_id) if workspace_id else None
    if request.user.is_superuser and not workspace_id:
        church_id = request.GET.get("church")
    financial_year_id = request.GET.get("financial_year")
    category_id = request.GET.get("category")

    targets = MemberAnnualTarget.objects.select_related(
        "member",
        "member__user",
        "church",
        "financial_year",
        "category",
    ).all()
    targets = scope_queryset_to_church(targets, request.user)

    if church_id:
        targets = targets.filter(church_id=church_id)

    if financial_year_id:
        targets = targets.filter(financial_year_id=financial_year_id)

    if category_id:
        targets = targets.filter(category_id=category_id)

    summary = list(
        targets.values("category__name")
        .annotate(
            total_target=Sum("target_amount"),
            total_contributed=Sum("contributed_amount"),
            total_remaining=Sum("remaining_amount"),
        )
        .order_by("category__name")
    )

    for item in summary:
        total_target = item["total_target"] or 0
        total_contributed = item["total_contributed"] or 0

        if total_target > 0:
            item["completion_percentage"] = round(
                (total_contributed / total_target) * 100, 2
            )
        else:
            item["completion_percentage"] = 0

    churches = scope_queryset_to_church(
        Church.objects.filter(is_active=True), request.user, church_field="pk"
    )
    financial_years = scope_queryset_to_church(
        FinancialYear.objects.all(), request.user
    )
    categories = scope_queryset_to_church(
        ContributionCategory.objects.filter(is_active=True), request.user
    )

    return render(
        request,
        "reports/contribution_summary.html",
        {
            "summary": summary,
            "churches": churches,
            "financial_years": financial_years,
            "categories": categories,
            "selected_church": church_id,
            "selected_financial_year": financial_year_id,
            "selected_category": category_id,
        },
    )


@report_access_required
def member_statement_report(request):
    """Build a filtered contribution statement for one authorized member."""

    member_id = request.GET.get("member")

    members = scope_queryset_to_church(
        Member.objects.select_related("user", "church", "jumuiya").all(),
        request.user,
    )

    selected_member = None
    targets = []
    contributions = []
    total_contributed = 0

    if member_id:
        selected_member = get_object_or_404(
            members, id=member_id
        )

        targets = MemberAnnualTarget.objects.filter(
            member=selected_member
        ).select_related("category", "financial_year")

        contributions = (
            Contribution.objects.filter(member=selected_member, status="POSTED")
            .select_related("category", "contribution_week", "financial_year")
            .order_by("-contribution_date")
        )

        total_contributed = (
            contributions.aggregate(total=models.Sum("amount"))["total"] or 0
        )

    return render(
        request,
        "reports/member_statement.html",
        {
            "members": members,
            "selected_member": selected_member,
            "targets": targets,
            "contributions": contributions,
            "total_contributed": total_contributed,
            "selected_member_id": member_id,
        },
    )


@report_access_required
def weekly_collection_report(request):
    """Summarize contribution collections by week and category."""

    week_id = request.GET.get("week")

    weeks = current_week_first(
        ContributionWeek.objects.select_related("church", "financial_year")
    )
    weeks = scope_queryset_to_church(weeks, request.user)

    selected_week = None
    summary = []
    grand_total = 0

    if week_id:
        selected_week = get_object_or_404(weeks, id=week_id)

        summary = (
            Contribution.objects.filter(
                contribution_week=selected_week, status="POSTED"
            )
            .values("category__name")
            .annotate(total_amount=Sum("amount"))
            .order_by("category__name")
        )

        grand_total = (
            Contribution.objects.filter(
                contribution_week=selected_week, status="POSTED"
            ).aggregate(total=Sum("amount"))["total"]
            or 0
        )

    return render(
        request,
        "reports/weekly_collection.html",
        {
            "weeks": weeks,
            "selected_week": selected_week,
            "summary": summary,
            "grand_total": grand_total,
            "selected_week_id": week_id,
        },
    )
