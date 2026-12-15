from django.contrib import messages
from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST

from churches.models import Church, ChurchGroup
from categories.services import create_default_categories
from web.forms import ChurchForm
from web.pagination import paginate_queryset
from web.access import (
    church_admin_required,
    member_management_required,
    scope_queryset_to_church,
    superuser_required,
    ChurchWorkspaceMiddleware,
)

from .forms import ChurchGroupForm, ChurchWorkspaceForm


@church_admin_required
def church_list(request):
    """Display the searchable, paginated church directory."""

    churches = Church.objects.order_by("church_name", "pk")
    if not request.user.is_superuser:
        churches = churches.filter(pk=request.user.church_id)
    churches = paginate_queryset(request, churches)

    return render(request, "churches/list.html", {
        "churches": churches,
        "workspace_form": ChurchWorkspaceForm(initial={"church": getattr(request, "workspace_church", None)}),
    })


@superuser_required
@require_POST
def church_workspace_update(request):
    """Apply the selected church to this administrator's browser session."""
    form = ChurchWorkspaceForm(request.POST)
    if form.is_valid():
        church = form.cleaned_data["church"]
        if church:
            request.session[ChurchWorkspaceMiddleware.session_key] = church.pk
            messages.success(request, f"Working church set to {church.church_name}.")
        else:
            request.session.pop(ChurchWorkspaceMiddleware.session_key, None)
            if getattr(request, "single_church_workspace", False):
                messages.success(request, f"Working church: {request.workspace_church.church_name}.")
            else:
                messages.success(request, "Switched to all churches.")
    else:
        messages.error(request, "Select an active church or choose all churches.")
    return redirect("web_churches")


@superuser_required
def church_create(request):
    """Create a church and its default configurable contribution categories."""

    if request.method == "POST":
        form = ChurchForm(request.POST)

        if form.is_valid():
            with transaction.atomic():
                church = form.save()
                create_default_categories(church)
            messages.success(
                request,
                "Church created with the default contribution categories.",
            )
            return redirect("web_churches")
    else:
        form = ChurchForm()

    return render(request, "churches/create.html", {"form": form})


@church_admin_required
def church_edit(request, church_id):
    """Update an existing church selected by its database identifier."""

    churches = Church.objects.all()
    if not request.user.is_superuser:
        churches = churches.filter(pk=request.user.church_id)
    church = get_object_or_404(churches, id=church_id)

    if request.method == "POST":
        form = ChurchForm(request.POST, instance=church)

        if form.is_valid():
            form.save()
            messages.success(request, "Church updated successfully.")
            return redirect("web_churches")
    else:
        form = ChurchForm(instance=church)

    return render(request, "churches/edit.html", {"form": form, "church": church})


def church_group_queryset_for_user(user):
    """Return church groups visible within the current administrator's scope."""

    groups = ChurchGroup.objects.select_related("church").annotate(
        member_count=Count("members")
    )
    return scope_queryset_to_church(groups, user)


@member_management_required
def church_group_list(request):
    """Display searchable church groups restricted to the current church."""

    groups = church_group_queryset_for_user(request.user).order_by(
        "church__church_name", "kind", "name", "pk"
    )
    search = request.GET.get("q", "").strip()[:120]
    kind = request.GET.get("kind", "")
    status = request.GET.get("status", "")
    if search:
        groups = groups.filter(Q(name__icontains=search) | Q(description__icontains=search))
    if kind in ChurchGroup.Kind.values:
        groups = groups.filter(kind=kind)
    if status in {"active", "inactive"}:
        groups = groups.filter(is_active=status == "active")
    return render(
        request,
        "churches/group_list.html",
        {
            "church_groups": paginate_queryset(request, groups),
            "group_kinds": ChurchGroup.Kind.choices,
            "search": search,
            "selected_kind": kind,
            "selected_status": status,
        },
    )


@member_management_required
def church_group_create(request):
    """Create a church group within the requesting user's allowed scope."""

    form = ChurchGroupForm(request.POST or None, request_user=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Church group created successfully.")
        return redirect("web_church_groups")

    return render(
        request,
        "churches/group_form.html",
        {"form": form, "submit_label": "Save Group"},
    )


@member_management_required
def church_group_edit(request, group_id):
    """Update a church group after applying church-level authorization."""

    church_group = get_object_or_404(
        church_group_queryset_for_user(request.user),
        id=group_id,
    )
    form = ChurchGroupForm(
        request.POST or None,
        instance=church_group,
        request_user=request.user,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Church group updated successfully.")
        return redirect("web_church_groups")

    return render(
        request,
        "churches/group_form.html",
        {"form": form, "submit_label": "Update Group"},
    )
