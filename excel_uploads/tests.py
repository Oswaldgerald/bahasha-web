from datetime import date
from decimal import Decimal
from io import BytesIO
from tempfile import TemporaryDirectory

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from openpyxl import Workbook

from categories.models import ContributionCategory
from audit_logs.models import AuditLog
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contributions.models import Contribution
from excel_uploads.models import ExcelUpload
from excel_uploads.services import process_excel_upload
from financial_years.models import FinancialYear
from members.models import Member
from users.models import User


class ExcelUploadProcessingTests(TestCase):
    def setUp(self):
        media = TemporaryDirectory()
        self.addCleanup(media.cleanup)
        settings = override_settings(MEDIA_ROOT=media.name)
        settings.enable()
        self.addCleanup(settings.disable)
        self.church = Church.objects.create(
            church_code="CH-004",
            church_name="Import Test Church",
        )
        self.admin = User.objects.create_user(
            username="import-admin",
            password="strong-test-password",
            full_name="Import Administrator",
            phone_number="255700000008",
            role="ADMIN",
            church=self.church,
        )
        member_user = User.objects.create_user(
            username="import-member",
            password="strong-test-password",
            full_name="Import Member",
            phone_number="255700000009",
            role="MEMBER",
            church=self.church,
        )
        Member.objects.create(
            user=member_user,
            church=self.church,
            bahasha_number="B-004",
            approval_status="APPROVED",
        )
        financial_year = FinancialYear.objects.create(
            church=self.church,
            year=2026,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=financial_year,
            week_number=1,
            sunday_date=date(2026, 1, 4),
        )
        category = ContributionCategory.objects.create(
            church=self.church,
            name="Import Offering",
            code="IMPORT",
        )

        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Bahasha Number", "Amount"])
        sheet.append(["B-004", 125])
        sheet.append(["B-004", "invalid"])
        content = BytesIO()
        workbook.save(content)

        self.upload = ExcelUpload.objects.create(
            church=self.church,
            financial_year=financial_year,
            contribution_week=week,
            selected_category=category,
            uploaded_by=self.admin,
            file=SimpleUploadedFile(
                "import.xlsx",
                content.getvalue(),
                content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            ),
            file_name="import.xlsx",
            upload_reference="UPL-PROCESS",
        )

    def test_processing_marks_bad_amount_without_crashing(self):
        process_excel_upload(self.upload)

        self.upload.refresh_from_db()
        self.assertEqual(self.upload.total_rows, 2)
        self.assertEqual(self.upload.valid_rows, 1)
        self.assertEqual(self.upload.failed_rows, 1)
        self.assertEqual(self.upload.total_amount, Decimal("125.00"))
        self.assertEqual(self.upload.status, "FAILED")

    def test_reprocessing_replaces_existing_validation_rows(self):
        process_excel_upload(self.upload)
        process_excel_upload(self.upload)

        self.assertEqual(self.upload.rows.count(), 2)

    def submit_workbook(self, rows=None, raw=None):
        if raw is None:
            workbook = Workbook()
            for row in rows:
                workbook.active.append(row)
            output = BytesIO()
            workbook.save(output)
            raw = output.getvalue()
        return self.client.post(reverse("web-api-v1:upload_validate"), {
            "financial_year": self.upload.financial_year_id, "contribution_week": self.upload.contribution_week_id,
            "selected_category": self.upload.selected_category_id, "file": SimpleUploadedFile("test.xlsx", raw),
        })

    def test_api_validates_before_posting_and_approves_only_once(self):
        self.client.force_login(self.admin)
        response = self.submit_workbook([["Bahasha Number", "Amount"], ["B-004", "125.23"]])
        self.assertEqual(response.status_code, 201, response.content)
        batch = ExcelUpload.objects.exclude(pk=self.upload.pk).get()
        detail = reverse("web-api-v1:upload_detail", args=[batch.pk])
        preview = self.client.get(detail).json()
        self.assertEqual(preview["upload"]["status"], "VALIDATED")
        self.assertEqual(preview["items"][0]["amount"], "125.23")
        self.assertFalse(Contribution.objects.exists())
        action = preview["upload"]["approve_url"]
        secured = Client(enforce_csrf_checks=True)
        secured.force_login(self.admin)
        self.assertEqual(secured.post(action).status_code, 403)
        secured.get(reverse("web_excel_upload_detail", args=[batch.pk]))
        headers = {"X-CSRFToken": secured.cookies["csrftoken"].value}
        self.assertEqual(secured.post(action, headers=headers).status_code, 200)
        self.assertEqual(secured.post(action, headers=headers).status_code, 409)
        self.assertEqual(Contribution.objects.get().amount, Decimal("125.23"))
        self.assertEqual(AuditLog.objects.filter(action="EXCEL_APPROVED", entity_id=str(batch.pk)).count(), 1)
        self.assertEqual(self.client.get(detail).json()["upload"]["status"], "POSTED")
        history = self.client.get(reverse("web-api-v1:upload_history")).json()
        self.assertNotIn("total_rows", history["items"][0])
        self.assertNotIn("valid_rows", history["items"][0])

    def test_api_rejects_bad_workbooks_and_failed_batches_cannot_post(self):
        self.client.force_login(self.admin)
        for response in (
            self.submit_workbook(raw=b"not a workbook"),
            self.submit_workbook([["Wrong", "Heading"], ["B-004", 50]]),
            self.submit_workbook([["Bahasha Number", "Amount"]]),
        ):
            self.assertEqual(response.status_code, 422, response.content)
            self.assertIn("file", response.json()["errors"])
        self.assertEqual(ExcelUpload.objects.count(), 1)
        response = self.submit_workbook([["Bahasha Number", "Amount"], ["B-004", "12.345"], ["UNKNOWN", 100]])
        self.assertEqual(response.status_code, 201, response.content)
        batch = ExcelUpload.objects.exclude(pk=self.upload.pk).get()
        result = self.client.get(reverse("web-api-v1:upload_detail", args=[batch.pk])).json()
        self.assertEqual(result["failed_rows"], 2)
        self.assertIsNone(result["upload"]["approve_url"])
        self.assertEqual(self.client.post(reverse("web-api-v1:upload_approve", args=[batch.pk])).status_code, 409)
        self.assertFalse(Contribution.objects.exists())

    def test_batch_detail_and_approval_hide_other_churches(self):
        other = Church.objects.create(church_code="OTHER-EXCEL", church_name="Other Church")
        self.admin.church = other
        self.admin.save(update_fields=["church"])
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("web-api-v1:upload_detail", args=[self.upload.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("web-api-v1:upload_approve", args=[self.upload.pk])).status_code, 404)
