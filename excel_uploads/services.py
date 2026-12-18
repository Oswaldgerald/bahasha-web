import uuid
from decimal import Decimal, InvalidOperation
from xml.etree.ElementTree import ParseError
from zipfile import BadZipFile, ZipFile

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from audit_logs.services import create_audit_log
from contributions.models import Contribution
from contributions.services import save_contributions
from contribution_weeks.services import lock_church_periods
from members.models import Member

from .models import ExcelUpload, ExcelUploadRow

MAX_WORKBOOK_ROWS = 5000
MAX_EXTRACTED_BYTES = 40 * 1024 * 1024
MAX_AMOUNT = Decimal("9999999999999.99")


class WorkbookError(ValueError):
    """A workbook rejected before validation results can be persisted."""


class UploadNotReady(ValueError):
    """An upload that can no longer transition to posted."""


@transaction.atomic
def create_excel_upload(form, uploaded_by):
    """Persist upload metadata, then parse its rows for administrator review."""

    upload = form.save(commit=False)
    upload.uploaded_by = uploaded_by
    upload.file_name = upload.file.name
    upload.upload_reference = f"UPL-{uuid.uuid4().hex[:10].upper()}"
    try:
        upload.save()
        return process_excel_upload(upload)
    except Exception:
        if upload.file and upload.file._committed:
            upload.file.delete(save=False)
        raise


@transaction.atomic
def process_excel_upload(upload: ExcelUpload):
    """Validate workbook rows and store their normalized processing results."""

    upload.rows.all().delete()

    upload.file.open("rb")
    workbook = None
    try:
        try:
            with ZipFile(upload.file) as archive:
                if sum(entry.file_size for entry in archive.infolist()) > MAX_EXTRACTED_BYTES:
                    raise WorkbookError("The workbook is too large when unpacked.")
            upload.file.seek(0)
            workbook = load_workbook(upload.file, read_only=True, data_only=True, keep_links=False)
        except (BadZipFile, InvalidFileException, KeyError, OSError, ParseError, TypeError, ValueError) as exc:
            if isinstance(exc, WorkbookError):
                raise
            raise WorkbookError("This file could not be read as an Excel workbook.") from exc
        sheet = workbook.active
        if sheet is None:
            raise WorkbookError("The workbook must contain a worksheet.")
        sheet.reset_dimensions()
        data_rows = sheet.iter_rows(min_row=1, max_col=2, values_only=True)
        header = next(data_rows, ())
        if tuple(str(value or "").strip().casefold() for value in header) != ("bahasha number", "amount"):
            raise WorkbookError("The first row must contain Bahasha Number and Amount, in that order.")

        total_rows = 0
        valid_rows = 0
        failed_rows = 0
        total_amount = Decimal("0.00")

        for index, row in enumerate(data_rows, start=2):
            if index > MAX_WORKBOOK_ROWS + 1:
                raise WorkbookError(f"The workbook must not exceed {MAX_WORKBOOK_ROWS:,} data rows.")
            bahasha_number = row[0] if len(row) > 0 else None
            raw_amount = row[1] if len(row) > 1 else None

            if bahasha_number is None and raw_amount is None:
                continue

            total_rows += 1
            normalized_number = str(bahasha_number if bahasha_number is not None else "").strip()

            try:
                amount = Decimal(str(raw_amount))
                if not amount.is_finite() or not 0 < amount <= MAX_AMOUNT or amount != amount.quantize(Decimal("0.01")):
                    raise ValueError
            except (InvalidOperation, TypeError, ValueError):
                ExcelUploadRow.objects.create(
                    upload=upload,
                    row_number=index,
                    bahasha_number=normalized_number[:100],
                    amount=Decimal("0.00"),
                    validation_status="INVALID",
                    error_message="Amount must be positive and fit the supported range with at most two decimal places",
                )
                failed_rows += 1
                continue

            if not normalized_number or len(normalized_number) > 100:
                ExcelUploadRow.objects.create(
                    upload=upload,
                    row_number=index,
                    bahasha_number=normalized_number[:100],
                    amount=amount,
                    validation_status="INVALID",
                    error_message="Bahasha number is missing or too long",
                )
                failed_rows += 1
                continue

            try:
                member = Member.objects.get(
                    bahasha_number=normalized_number,
                    church=upload.church,
                    approval_status="APPROVED",
                    is_active=True,
                )
            except Member.DoesNotExist:
                ExcelUploadRow.objects.create(
                    upload=upload,
                    row_number=index,
                    bahasha_number=normalized_number,
                    amount=amount,
                    validation_status="INVALID",
                    error_message="Bahasha number not found or member not active and approved",
                )
                failed_rows += 1
                continue

            ExcelUploadRow.objects.create(
                upload=upload,
                row_number=index,
                bahasha_number=normalized_number,
                amount=amount,
                resolved_member=member,
                validation_status="VALID",
            )
            valid_rows += 1
            total_amount += amount
            if total_amount > MAX_AMOUNT:
                raise WorkbookError("The workbook total exceeds the supported amount range.")
        if not total_rows:
            raise WorkbookError("The workbook contains no contribution rows.")
    except (BadZipFile, ParseError, InvalidFileException) as exc:
        raise WorkbookError("This file could not be read as an Excel workbook.") from exc
    finally:
        if workbook is not None:
            workbook.close()
        upload.file.close()

    upload.total_rows = total_rows
    upload.valid_rows = valid_rows
    upload.failed_rows = failed_rows
    upload.total_amount = total_amount
    upload.status = "VALIDATED" if failed_rows == 0 else "FAILED"
    upload.save()

    return upload

@transaction.atomic
def approve_excel_upload(upload: ExcelUpload, approved_by):
    """Atomically convert valid, unposted upload rows into contributions."""

    lock_church_periods(upload.church_id)
    upload = ExcelUpload.objects.select_for_update().get(pk=upload.pk)
    if upload.status != "VALIDATED":
        raise UploadNotReady("Only validated uploads can be approved.")
    valid_rows = upload.rows.filter(validation_status="VALID")
    if upload.contribution_week.is_closed or not upload.selected_category.is_active:
        raise UploadNotReady("The selected week must be open and the category active.")

    contributions = []
    for row in valid_rows:
        if row.resolved_member_id is None:
            raise ValidationError("A matched member is no longer available. Validate a new workbook.")
        contributions.append(Contribution(
            church=upload.church,
            member=row.resolved_member,
            bahasha_number=row.bahasha_number,
            financial_year=upload.financial_year,
            contribution_week=upload.contribution_week,
            category=upload.selected_category,
            amount=row.amount,
            contribution_date=upload.contribution_week.sunday_date,
            source="EXCEL_UPLOAD",
            status="POSTED",
            reference_number=f"EXCEL-{upload.id}-{row.id}",
            posted_by=approved_by,
        ))

    if not contributions or len(contributions) != upload.valid_rows or upload.failed_rows:
        raise UploadNotReady("This upload does not contain a complete validated batch.")
    save_contributions(contributions)

    upload.status = "POSTED"
    upload.approved_by = approved_by
    upload.approved_at = timezone.now()
    upload.save()

    return upload


@transaction.atomic
def post_excel_batch(upload, request):
    """Post and audit a reviewed batch in the same database transaction."""
    upload = approve_excel_upload(upload, request.user)
    create_audit_log(
        user=request.user, church=upload.church, action="EXCEL_APPROVED",
        description=f"Approved contribution upload {upload.upload_reference}.",
        entity_type="ExcelUpload", entity_id=upload.pk, request=request,
    )
    return upload
