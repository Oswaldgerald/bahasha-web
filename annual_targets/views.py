from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.access import finance_management_required
from web.finance import finance_screen


@never_cache
@finance_management_required
@require_GET
def annual_target_list(request):
    """Host the React annual-targets directory."""
    return finance_screen(request, "annual-targets")


@never_cache
@finance_management_required
@require_GET
def annual_target_create(request):
    """Host the React annual-targets create form."""
    return finance_screen(request, "annual-targets", create=True)


@never_cache
@finance_management_required
@require_GET
def annual_target_edit(request, target_id):
    """Host the React editor for an authorized record."""
    return finance_screen(request, "annual-targets", pk=target_id)
