from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect
from django.db import transaction
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from contribution_weeks.services import lock_church_periods, set_week_availability
from web.finance_api import setup_queryset
from web.access import finance_management_required
from web.finance import finance_screen


@never_cache
@finance_management_required
@require_GET
def contribution_week_list(request):
    """Host the React weeks directory."""
    return finance_screen(request, "weeks")


@never_cache
@finance_management_required
@require_GET
def contribution_week_create(request):
    """Host the React weeks create form."""
    return finance_screen(request, "weeks", create=True)


@never_cache
@finance_management_required
@require_GET
def contribution_week_edit(request, week_id):
    """Host the React editor for an authorized record."""
    return finance_screen(request, "weeks", pk=week_id)


@never_cache
@finance_management_required
@require_GET
def contribution_week_generate(request):
    """Host the React contribution schedule generator."""
    return finance_screen(request, "weeks", generate=True)


@transaction.atomic
def change_week_state(request, week_id, *, active):
    """Keep legacy week action URLs using the same scoped period service."""
    weeks = setup_queryset(request.user, "weeks")
    week = get_object_or_404(weeks, pk=week_id)
    lock_church_periods(week.church_id)
    week = get_object_or_404(weeks.select_for_update(), pk=week_id)
    set_week_availability(week, active=active)
    messages.success(request, f"Week {week.week_number} {'activated' if active else 'closed'}.")
    return redirect("web_contribution_weeks")


@finance_management_required
@require_POST
def contribution_week_activate(request, week_id):
    """Activate an authorized week through the legacy POST URL."""
    return change_week_state(request, week_id, active=True)


@finance_management_required
@require_POST
def contribution_week_close(request, week_id):
    """Close an authorized week through the legacy POST URL."""
    return change_week_state(request, week_id, active=False)
