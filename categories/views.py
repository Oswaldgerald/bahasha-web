from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.access import church_admin_required
from web.finance import finance_screen


@never_cache
@church_admin_required
@require_GET
def category_list(request):
    """Host the React categories directory."""
    return finance_screen(request, "categories")


@never_cache
@church_admin_required
@require_GET
def category_create(request):
    """Host the React categories create form."""
    return finance_screen(request, "categories", create=True)


@never_cache
@church_admin_required
@require_GET
def category_edit(request, category_id):
    """Host the React editor for an authorized record."""
    return finance_screen(request, "categories", pk=category_id)
