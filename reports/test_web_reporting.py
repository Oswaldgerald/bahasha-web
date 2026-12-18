from datetime import date
from decimal import Decimal

from django.test import Client, TestCase
from django.urls import reverse

from annual_targets.models import MemberAnnualTarget
from audit_logs.models import AuditLog
from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contributions.models import Contribution
from financial_years.models import FinancialYear
from members.models import Member
from notifications.models import Notification
from users.models import User


class StaffReportingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.own = cls.make_church(1)
        cls.other = cls.make_church(2)
        cls.admin = User.objects.create_user(username="report-admin", full_name="Report Admin",
                                             phone_number="255700099903", role="ADMIN", church=cls.own["church"])

    @classmethod
    def make_church(cls, index):
        church = Church.objects.create(church_code=f"REP-{index}", church_name=f"Church {index}")
        user = User.objects.create_user(username=f"report-member-{index}", full_name=f"Member {index}",
                                        phone_number=f"25570009990{index}", role="MEMBER", church=church)
        member = Member.objects.create(user=user, church=church, bahasha_number=f"REP-{index}", approval_status="APPROVED")
        category = ContributionCategory.objects.create(church=church, name="Sadaka", key="sadaka")
        year = FinancialYear.objects.create(church=church, year=2026, start_date=date(2026, 1, 1), end_date=date(2026, 12, 31))
        week = ContributionWeek.objects.create(church=church, financial_year=year, week_number=1, sunday_date=date(2026, 1, 4))
        for status in ("POSTED", "PENDING"):
            Contribution.objects.create(
                church=church, member=member, bahasha_number=member.bahasha_number, financial_year=year,
                contribution_week=week, category=category, amount=Decimal("12.50"),
                contribution_date=week.sunday_date, status=status, source="MANUAL_ENTRY", reference_number=f"{index}-{status}",
            )
        MemberAnnualTarget.objects.create(church=church, member=member, financial_year=year,
                                          category=category, target_amount=Decimal("100.00"), contributed_amount=Decimal("12.50"))
        return {"church": church, "member": member, "category": category, "year": year, "week": week}

    def setUp(self):
        self.client.force_login(self.admin)

    def test_report_totals_and_cross_church_selections(self):
        summary = reverse("web-api-v1:report_summary")
        result = self.client.get(summary, {"church": self.other["church"].pk}).json()
        self.assertEqual(len(result["items"]), 1)
        self.assertEqual(result["items"][0]["contributed"], "12.50")
        self.assertEqual(result["items"][0]["remaining"], "87.50")
        self.assertEqual(result["churches"], [])
        self.assertEqual(self.client.get(summary, {"category": self.other["category"].pk}).status_code, 404)
        for endpoint, key in (("report_member_statement", "member"), ("report_weekly_collection", "week")):
            url = reverse(f"web-api-v1:{endpoint}")
            data = self.client.get(url, {key: self.own[key].pk}).json()
            self.assertEqual(data["total"], "12.50")
            self.assertEqual(len(data["contributions"] if key == "member" else data["items"]), 1)
            self.assertEqual(self.client.get(url, {key: self.other[key].pk}).status_code, 404)
            self.assertEqual(self.client.get(url, {key: "invalid"}).status_code, 404)

    def test_superuser_summary_does_not_merge_same_named_categories_across_churches(self):
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_superuser"])
        endpoint = reverse("web-api-v1:report_summary")
        self.assertEqual(len(self.client.get(endpoint).json()["items"]), 2)
        result = self.client.get(endpoint, {"church": self.other["church"].pk}).json()
        self.assertEqual([item["id"] for item in result["items"]], [self.other["category"].pk])
        self.assertEqual([year["id"] for year in result["years"]], [self.other["year"].pk])

    def test_publish_notification_requires_csrf_and_records_a_scoped_audit_event(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        endpoint = reverse("web-api-v1:notification_publish")
        data = {"church": self.other["church"].pk, "title": "Sunday Reminder", "message": "Service starts at 9.",
                "notification_type": "REMINDER", "target_role": "MEMBER"}
        self.assertEqual(client.post(endpoint, data, content_type="application/json").status_code, 403)
        client.get(reverse("web_notification_create"))
        headers = {"X-CSRFToken": client.cookies["csrftoken"].value}
        invalid = client.post(endpoint, {**data, "target_role": "INVALID"}, headers=headers, content_type="application/json")
        self.assertEqual(invalid.status_code, 422)
        self.assertFalse(Notification.objects.exists())
        result = client.post(endpoint, data, headers=headers, content_type="application/json")
        self.assertEqual(result.status_code, 201, result.content)
        notice = Notification.objects.get()
        self.assertEqual(notice.church, self.own["church"])
        self.assertEqual((notice.status, notice.target_role), ("SENT", "MEMBER"))
        self.assertIsNotNone(notice.sent_at)
        self.assertTrue(AuditLog.objects.filter(church=notice.church, entity_type="Notification", entity_id=str(notice.pk)).exists())
        self.assertEqual(client.get(endpoint, {"q": "sunday", "status": "SENT"}).json()["items"][0]["audience"], "Member")

    def test_auditor_has_read_only_paginated_activity_and_cannot_publish(self):
        for index in range(21):
            AuditLog.objects.create(church=self.own["church"], user=self.admin, action="LOGIN", description=f"Sign-in {index}",
                                    ip_address="127.0.0.1")
        AuditLog.objects.create(church=self.other["church"], action="LOGIN", description="Other church activity")
        self.admin.role = "AUDITOR"
        self.admin.save(update_fields=["role"])
        endpoint = reverse("web-api-v1:audit_directory")
        result = self.client.get(endpoint, {"action": "LOGIN", "page": 2}).json()
        self.assertEqual((result["count"], result["page"], len(result["items"])), (21, 2, 1))
        self.assertNotIn("ip_address", result["items"][0])
        self.assertEqual(self.client.post(endpoint, {}).status_code, 405)
        self.assertEqual(self.client.get(reverse("web-api-v1:notification_directory")).status_code, 403)
        self.client.force_login(self.own["member"].user)
        for name in ("report_summary", "audit_directory", "notification_editor"):
            self.assertEqual(self.client.get(reverse(f"web-api-v1:{name}")).status_code, 403)
