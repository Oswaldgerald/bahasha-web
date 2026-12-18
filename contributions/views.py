from django.http import Http404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from ninja.errors import HttpError

from contributions.web_api import contribution_record
from web.access import finance_management_required
from web.contribution_screen import contribution_screen


@never_cache
@finance_management_required
@require_GET
def contribution_list(request):
    """Host the unified React workspace with the selected tab."""
    return contribution_screen(request, request.GET.get("tab", "records"))


@never_cache
@finance_management_required
@require_GET
def contribution_create(request):
    """Keep the manual entry bookmark in the unified workspace."""
    return contribution_screen(request, "manual")


@never_cache
@finance_management_required
@require_GET
def contribution_edit(request, contribution_id):
    """Host the scoped React correction editor."""
    try:
        contribution_record(request.user, contribution_id)
    except HttpError as exc:
        raise Http404(str(exc)) from exc
    return contribution_screen(request, "edit", contribution_id)
