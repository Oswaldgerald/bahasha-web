from django.contrib import messages
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from churches.forms import ChurchWorkspaceForm
from churches.services import set_workspace
from churches.web_api import configuration_queryset
from django.shortcuts import get_object_or_404
from web.access import church_admin_required, member_management_required, superuser_required
from web.configuration import configuration_screen


@never_cache
@church_admin_required
@require_GET
def church_list(request):
    """Host the React church settings directory."""
    return configuration_screen(request, "church", "configuration_churches")


@superuser_required
@require_POST
def church_workspace_update(request):
    """Keep the existing browser endpoint for workspace selection."""
    form = ChurchWorkspaceForm(request.POST)
    if form.is_valid():
        church = form.cleaned_data["church"]
        set_workspace(request, church)
        messages.success(request, f"Working church: {church.church_name}." if church else "Workspace updated.")
    else:
        messages.error(request, "Select an active church or choose all churches.")
    return redirect("web_churches")


@never_cache
@superuser_required
@require_GET
def church_create(request):
    """Host the React Add Church screen for system administrators."""
    return configuration_screen(request, "church", "configuration_church_form", "configuration_church_create")


@never_cache
@church_admin_required
@require_GET
def church_edit(request, church_id):
    """Host the React church editor after checking record access."""
    get_object_or_404(configuration_queryset(request.user, "church"), pk=church_id)
    return configuration_screen(request, "church", "configuration_church_edit_form", "configuration_church_update", church_id)


@never_cache
@member_management_required
@require_GET
def church_group_list(request):
    """Host the React church groups directory."""
    return configuration_screen(request, "group", "configuration_groups")


@never_cache
@member_management_required
@require_GET
def church_group_create(request):
    """Host the React Add Group screen."""
    return configuration_screen(request, "group", "configuration_group_form", "configuration_group_create")


@never_cache
@member_management_required
@require_GET
def church_group_edit(request, group_id):
    """Host the React group editor within the authorized workspace."""
    get_object_or_404(configuration_queryset(request.user, "group"), pk=group_id)
    return configuration_screen(request, "group", "configuration_group_edit_form", "configuration_group_update", group_id)
