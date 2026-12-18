from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from excel_uploads.services import UploadNotReady, post_excel_batch
from excel_uploads.web_api import uploads_for
from web.access import finance_management_required
from web.contribution_screen import contribution_screen


@never_cache
@finance_management_required
@require_GET
def excel_upload_list(request):
    """Keep upload history bookmarks on the React workspace."""
    return contribution_screen(request, "uploads")


@never_cache
@finance_management_required
@require_GET
def excel_upload_create(request):
    """Keep upload form bookmarks on the React workspace."""
    return contribution_screen(request, "upload")


@never_cache
@finance_management_required
@require_GET
def excel_upload_detail(request, upload_id):
    """Host the React batch preview after checking church access."""
    get_object_or_404(uploads_for(request.user), pk=upload_id)
    return contribution_screen(request, "detail", upload_id)


@finance_management_required
@require_POST
def excel_upload_approve(request, upload_id):
    """Keep the legacy POST URL on the shared batch posting service."""
    upload = get_object_or_404(uploads_for(request.user), pk=upload_id)
    try:
        post_excel_batch(upload, request)
    except UploadNotReady as exc:
        messages.error(request, str(exc))
    except (ValidationError, IntegrityError):
        messages.error(request, "This batch could not be posted. Review its contribution data.")
    else:
        messages.success(request, "Upload approved and contributions posted.")
    return redirect("web_excel_upload_detail", upload_id=upload_id)
