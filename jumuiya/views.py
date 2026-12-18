from django.shortcuts import get_object_or_404
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from churches.web_api import configuration_queryset
from web.access import member_management_required
from web.configuration import configuration_screen


@never_cache
@member_management_required
@require_GET
def jumuiya_list(request):
    """Host the React Jumuiya directory."""
    return configuration_screen(request, "jumuiya", "configuration_jumuiya")


@never_cache
@member_management_required
@require_GET
def jumuiya_create(request):
    """Host the React Add Jumuiya screen."""
    return configuration_screen(request, "jumuiya", "configuration_jumuiya_form", "configuration_jumuiya_create")


@never_cache
@member_management_required
@require_GET
def jumuiya_edit(request, jumuiya_id):
    """Host the React Jumuiya editor within the authorized workspace."""
    get_object_or_404(configuration_queryset(request.user, "jumuiya"), pk=jumuiya_id)
    return configuration_screen(request, "jumuiya", "configuration_jumuiya_edit_form", "configuration_jumuiya_update", jumuiya_id)
