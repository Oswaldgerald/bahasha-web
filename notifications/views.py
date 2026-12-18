from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.access import notification_management_required
from web.reporting_screen import reporting_screen


@never_cache
@notification_management_required
@require_GET
def notification_list(request):
    """Host the authorized React notifications screen."""
    return reporting_screen(request, "notifications", "notification_directory")


@never_cache
@notification_management_required
@require_GET
def notification_create(request):
    """Host the authorized React compose screen."""
    return reporting_screen(request, "compose", "notification_editor", "notification_publish")
