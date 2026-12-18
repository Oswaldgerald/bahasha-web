from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.access import report_access_required
from web.reporting_screen import reporting_screen


@never_cache
@report_access_required
@require_GET
def contribution_summary_report(request):
    """Host the authorized React summary screen."""
    return reporting_screen(request, "summary", "report_summary")


@never_cache
@report_access_required
@require_GET
def member_statement_report(request):
    """Host the authorized React statement screen."""
    return reporting_screen(request, "statement", "report_member_statement")


@never_cache
@report_access_required
@require_GET
def weekly_collection_report(request):
    """Host the authorized React weekly screen."""
    return reporting_screen(request, "weekly", "report_weekly_collection")
