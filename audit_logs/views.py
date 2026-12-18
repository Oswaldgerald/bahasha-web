from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.access import audit_access_required
from web.reporting_screen import reporting_screen


@never_cache
@audit_access_required
@require_GET
def audit_log_list(request):
    """Host the authorized React audit screen."""
    return reporting_screen(request, "audit", "audit_directory")
