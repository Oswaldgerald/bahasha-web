from datetime import datetime

from django.core.exceptions import ValidationError
from django.db import IntegrityError
from django.db.models import Sum
from django.urls import reverse
from ninja import Schema
from ninja.errors import HttpError

from contributions.web_api import Editor, Error, Page, READ_ERRORS, Saved, WRITE_ERRORS
from contributions.web_api import editor, pagination, require_finance, router, scoped_fields
from excel_uploads.models import ExcelUpload
from excel_uploads.services import UploadNotReady, WorkbookError, create_excel_upload, post_excel_batch
from web.access import scope_queryset_to_church
from web.form_specs import error_payload
from web.forms import ExcelUploadForm
from web.pagination import paginate_queryset


class Upload(Schema):
    """One validation batch without storage paths or redundant row totals."""

    id: int
    reference: str
    filename: str
    church: str
    year: int
    week: int
    category: str
    uploaded_at: datetime
    uploaded_by: str
    approved_at: datetime | None
    approved_by: str | None
    amount: str
    status: str
    status_label: str
    detail_url: str
    approve_url: str | None


class Uploads(Page):
    """Paginated upload history with aggregate amount."""

    items: list[Upload]
    amount: str


class ValidationRow(Schema):
    """An individual row matched to a member or annotated with an error."""

    number: int
    bahasha_number: str
    amount: str
    member: str | None
    valid: bool
    error: str | None


class Batch(Page):
    """A batch and its paginated validation results."""

    upload: Upload
    items: list[ValidationRow]
    failed_rows: int


def uploads_for(actor):
    """Resolve upload batches only in the current church workspace."""
    return scope_queryset_to_church(ExcelUpload.objects.all(), actor).select_related(
        "church", "financial_year", "contribution_week", "selected_category", "uploaded_by", "approved_by",
    )


def get_batch(actor, pk):
    """Return a batch within scope or a non-disclosing 404."""
    upload = uploads_for(actor).filter(pk=pk).first()
    if upload is None:
        raise HttpError(404, "Contribution upload not found.")
    return upload


def upload_data(upload):
    """Serialize review status and actions without exposing workbook media."""
    args = [upload.pk]
    return {"id": upload.pk, "reference": upload.upload_reference, "filename": upload.file_name,
            "church": upload.church.church_name, "year": upload.financial_year.year,
            "week": upload.contribution_week.week_number, "category": upload.selected_category.name,
            "uploaded_at": upload.uploaded_at,
            "uploaded_by": (upload.uploaded_by.full_name or upload.uploaded_by.username) if upload.uploaded_by else "System",
            "approved_at": upload.approved_at,
            "approved_by": (upload.approved_by.full_name or upload.approved_by.username) if upload.approved_by else None,
            "amount": str(upload.total_amount), "status": upload.status, "status_label": upload.get_status_display(),
            "detail_url": reverse("web_excel_upload_detail", args=args),
            "approve_url": reverse("web-api-v1:upload_approve", args=args) if upload.status == "VALIDATED" else None}


@router.get("/uploads/", response={200: Uploads, **READ_ERRORS})
def upload_history(request, upload_page: str = "1"):
    """List upload batches newest first without validation row counts."""
    require_finance(request.user)
    uploads = uploads_for(request.user).order_by("-uploaded_at", "-pk")
    amount = uploads.aggregate(total=Sum("total_amount", default=0))["total"]
    page = paginate_queryset(request, uploads, page_parameter="upload_page")
    return {**pagination(page), "amount": str(amount), "items": [upload_data(upload) for upload in page]}


@router.get("/uploads/form/", response={200: Editor, **READ_ERRORS})
def upload_form(request, church: str | None = None, year: str | None = None):
    """Return the upload context with scoped and ordered week choices."""
    require_finance(request.user)
    return editor(scoped_fields(ExcelUploadForm(request_user=request.user), church=church, year=year))


UPLOAD_FIELDS = {"requestBody": {"content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["financial_year", "contribution_week", "selected_category", "file"],
    "properties": {"church": {"type": "integer"}, "financial_year": {"type": "integer"},
                   "contribution_week": {"type": "integer"}, "selected_category": {"type": "integer"},
                   "file": {"type": "string", "format": "binary"}},
}}}}}


@router.post("/uploads/", response={201: Saved, **WRITE_ERRORS}, openapi_extra=UPLOAD_FIELDS)
def upload_validate(request):
    """Parse and validate one workbook without posting any contributions."""
    require_finance(request.user)
    form = scoped_fields(ExcelUploadForm(request.POST, request.FILES, request_user=request.user))
    if not form.is_valid():
        return 422, error_payload(form)
    if form.cleaned_data["contribution_week"].is_closed:
        return 422, {"errors": {"contribution_week": ["Select an open contribution week."]}}
    try:
        upload = create_excel_upload(form, request.user)
    except WorkbookError as exc:
        return 422, {"errors": {"file": [str(exc)]}}
    except IntegrityError:
        return 409, {"detail": "The workbook could not be saved due to a conflicting record."}
    return 201, {"redirect": reverse("web_excel_upload_detail", args=[upload.pk])}


@router.get("/uploads/{int:pk}/", response={200: Batch, **READ_ERRORS})
def upload_detail(request, pk: int, row_page: str = "1"):
    """Return one scoped batch and a page of its validation rows."""
    require_finance(request.user)
    upload = get_batch(request.user, pk)
    rows = upload.rows.select_related("resolved_member__user").order_by("row_number", "pk")
    page = paginate_queryset(request, rows, per_page=25, page_parameter="row_page")
    return {**pagination(page), "upload": upload_data(upload), "failed_rows": upload.failed_rows, "items": [{
        "number": row.row_number, "bahasha_number": row.bahasha_number, "amount": str(row.amount),
        "member": row.resolved_member.user.full_name if row.resolved_member else None,
        "valid": row.validation_status == "VALID", "error": row.error_message,
    } for row in page]}


@router.post("/uploads/{int:pk}/approve/", response={200: Saved, **READ_ERRORS, 409: Error})
def upload_approve(request, pk: int):
    """Post a validated batch once, or leave it unchanged if posting fails."""
    require_finance(request.user)
    upload = get_batch(request.user, pk)
    try:
        post_excel_batch(upload, request)
    except UploadNotReady as exc:
        raise HttpError(409, str(exc)) from exc
    except (ValidationError, IntegrityError) as exc:
        raise HttpError(409, "The batch is no longer eligible to post. Review its period, category, and member records.") from exc
    return {"redirect": reverse("web_excel_upload_detail", args=[pk])}
