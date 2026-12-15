from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.shortcuts import render

from annual_targets.models import MemberAnnualTarget
from web.forms import MemberAnnualTargetForm
from web.pagination import paginate_queryset
from web.access import finance_management_required, scope_queryset_to_church


@finance_management_required
def annual_target_list(request):
    """Display annual member targets visible to the requesting user."""

    targets = MemberAnnualTarget.objects.select_related(
        "member",
        "member__user",
        "church",
        "financial_year",
        "category",
    ).order_by(
        "-financial_year__year",
        "member__user__full_name",
        "category__display_order",
    )
    targets = scope_queryset_to_church(targets, request.user)
    targets = paginate_queryset(request, targets)

    return render(request, "annual_targets/list.html", {"targets": targets})


@finance_management_required
def annual_target_create(request):
    """Create an annual target from church-scoped member and category choices."""

    if request.method == "POST":
        form = MemberAnnualTargetForm(request.POST, request_user=request.user)

        if form.is_valid():
            form.save()
            messages.success(request, "Annual target created successfully.")
            return redirect("web_annual_targets")
    else:
        form = MemberAnnualTargetForm(
            request_user=request.user, member_id=request.GET.get("member")
        )

    return render(request, "annual_targets/create.html", {
        "form": form,
        "pledge_periods": form.pledge_preview_periods(),
    })


@finance_management_required
def annual_target_edit(request, target_id):
    """Update an annual target while preserving church ownership."""

    target = get_object_or_404(
        scope_queryset_to_church(MemberAnnualTarget.objects.all(), request.user),
        id=target_id,
    )

    if request.method == "POST":
        form = MemberAnnualTargetForm(
            request.POST,
            instance=target,
            request_user=request.user,
        )

        if form.is_valid():
            form.save()
            messages.success(request, "Annual target updated successfully.")
            return redirect("web_annual_targets")
    else:
        form = MemberAnnualTargetForm(instance=target, request_user=request.user)

    return render(request, "annual_targets/edit.html", {"form": form, "target": target})
