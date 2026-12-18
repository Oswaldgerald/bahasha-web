from django.shortcuts import render
from django.views.decorators.cache import never_cache

from web.access import staff_dashboard_required


@never_cache
@staff_dashboard_required
def dashboard(request):
    """Host the React staff dashboard without embedding its data."""
    return render(request, "dashboard/react.html")
