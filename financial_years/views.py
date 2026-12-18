from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.access import finance_management_required
from web.finance import finance_screen


@never_cache
@finance_management_required
@require_GET
def financial_year_list(request):
    """Host the React financial-years directory."""
    return finance_screen(request, "financial-years")


@never_cache
@finance_management_required
@require_GET
def financial_year_create(request):
    """Host the React financial-years create form."""
    return finance_screen(request, "financial-years", create=True)


@never_cache
@finance_management_required
@require_GET
def financial_year_edit(request, financial_year_id):
    """Host the React editor for an authorized record."""
    return finance_screen(request, "financial-years", pk=financial_year_id)
