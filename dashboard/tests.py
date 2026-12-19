from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from annual_targets.models import MemberAnnualTarget
from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from contributions.models import Contribution
from excel_uploads.models import ExcelUpload
from financial_years.models import FinancialYear
from members.models import Member
from users.models import User


class StaffDashboardApiTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.church = cls.create_church_data(1, 2025, "100.25")
        cls.other_church = cls.create_church_data(2, 2026, "500.75")
        cls.admin = User.objects.create_user(
            username="dashboard-finance",
            phone_number="255700000003",
            role="MEMBER",
            additional_roles=["FINANCE_OFFICER"],
            church=cls.church,
        )
        cls.member = User.objects.get(username="member-1")
        cls.auditor = User.objects.create_user(
            username="dashboard-auditor",
            phone_number="255700000004",
            role="AUDITOR",
            church=cls.church,
        )
        cls.superuser = User.objects.create_superuser(
            username="dashboard-superuser",
            phone_number="255700000005",
            role="ADMIN",
        )

    @classmethod
    def create_church_data(cls, index, year, amount):
        church = Church.objects.create(church_name=f"Church {index}", church_code=f"CH-{index}")
        account = User.objects.create_user(
            username=f"member-{index}", phone_number=f"25570000000{index}",
            role="MEMBER", church=church,
        )
        member = Member.objects.create(
            user=account, church=church, bahasha_number=str(index),
            approval_status="APPROVED",
        )
        period = FinancialYear.objects.create(
            church=church, year=year, is_active=True,
            start_date=date(year, 1, 1), end_date=date(year, 12, 31),
        )
        week = ContributionWeek.objects.create(
            church=church, financial_year=period, week_number=index,
            sunday_date=date(year, 1, 5 if year == 2025 else 11), is_active=True,
        )
        category = ContributionCategory.objects.create(church=church, name=f"Sadaka {index}")
        for status in ("POSTED", "PENDING"):
            Contribution.objects.create(
                church=church, member=member, bahasha_number=member.bahasha_number,
                financial_year=period, contribution_week=week, category=category,
                amount=Decimal(amount), contribution_date=week.sunday_date,
                source="MANUAL_ENTRY", status=status, reference_number=f"{index}-{status}",
            )
        MemberAnnualTarget.objects.create(
            church=church, member=member, financial_year=period,
            category=category, target_amount=Decimal("1000.00"),
        )
        ExcelUpload.objects.create(
            church=church, financial_year=period, contribution_week=week,
            selected_category=category, uploaded_by=account,
            file=f"excel_uploads/sadaka-{index}.xlsx", file_name=f"sadaka-{index}.xlsx",
            upload_reference=f"UPL-{index}", status="VALIDATED",
        )
        return church

    def get_session(self):
        return self.client.get(reverse("web-api-v1:session"))

    def get_dashboard(self):
        return self.client.get(reverse("web-api-v1:dashboard"))

    def test_endpoints_reject_anonymous_users_and_members(self):
        for status, user in ((401, None), (403, self.member)):
            if user:
                self.client.force_login(user)
            for response in (self.get_session(), self.get_dashboard()):
                self.assertEqual(response.status_code, status)
                self.assertIn("detail", response.json())
                self.assertIn("no-store", response["Cache-Control"])

    def test_assigned_finance_staff_see_only_their_church(self):
        self.client.force_login(self.admin)
        session = self.get_session().json()
        self.assertEqual(session["workspace"]["id"], self.church.pk)
        self.assertTrue(session["capabilities"]["finance_management"])
        self.assertFalse(session["capabilities"]["church_admin"])
        links = {link["href"] for group in session["navigation"] for link in group["links"]}
        self.assertIn(reverse("web_contributions"), links)
        self.assertNotIn(reverse("web_users"), links)
        dashboard = self.get_dashboard().json()
        self.assertEqual(dashboard["total_members"], 1)
        self.assertEqual(dashboard["total_contributions"], 1)
        self.assertEqual(dashboard["total_contributed"], "100.25")
        self.assertEqual(dashboard["active_years"], [2025])
        self.assertEqual(dashboard["active_weeks"][0]["week_number"], 1)
        self.assertEqual([row["category"] for row in dashboard["category_performance"]], ["Sadaka 1"])
        self.assertEqual([row["amount"] for row in dashboard["recent_contributions"]], ["100.25"])
        self.assertEqual([row["file_name"] for row in dashboard["recent_uploads"]], ["sadaka-1.xlsx"])

    def test_auditors_can_read_dashboard_without_upload_metadata(self):
        self.client.force_login(self.auditor)
        self.assertFalse(self.get_session().json()["capabilities"]["finance_management"])
        self.assertEqual(self.get_dashboard().json()["recent_uploads"], [])

    def test_superuser_scope_tracks_all_selected_and_sole_active_church(self):
        self.client.force_login(self.superuser)
        self.assertIsNone(self.get_session().json()["workspace"])
        self.assertEqual(self.get_dashboard().json()["total_contributed"], "601.00")

        session = self.client.session
        session["workspace_church_id"] = self.church.pk
        session.save()
        self.assertEqual(self.get_session().json()["workspace"]["id"], self.church.pk)
        self.assertEqual(self.get_dashboard().json()["total_contributed"], "100.25")

        Church.objects.filter(pk=self.church.pk).update(is_active=False)
        self.assertEqual(self.get_session().json()["workspace"]["id"], self.other_church.pk)
        self.assertEqual(self.get_dashboard().json()["total_contributed"], "500.75")

    def add_period(self, church, year, *, is_active):
        """Add a second year with its own target, opening balance, and posting."""
        member = Member.objects.get(church=church)
        category = ContributionCategory.objects.get(church=church)
        period = FinancialYear.objects.create(
            church=church, year=year, is_active=is_active,
            start_date=date(year, 1, 1), end_date=date(year, 12, 31),
        )
        week = ContributionWeek.objects.create(
            church=church, financial_year=period, week_number=40, sunday_date=date(year, 1, 7),
        )
        Contribution.objects.create(
            church=church, member=member, bahasha_number=member.bahasha_number,
            financial_year=period, contribution_week=week, category=category,
            amount=Decimal("40.00"), contribution_date=week.sunday_date,
            source="MANUAL_ENTRY", status="POSTED", reference_number=f"{church.pk}-{year}",
        )
        MemberAnnualTarget.objects.create(
            church=church, member=member, financial_year=period, category=category,
            target_amount=Decimal("200.00"), opening_amount=Decimal("10.00"),
            contributed_amount=Decimal("50.00"),
        )

    def assert_figures(self, data, *, years, contributed, target, count):
        self.assertEqual(data["active_years"], years)
        self.assertEqual(Decimal(data["total_contributed"]), Decimal(contributed))
        self.assertEqual(Decimal(data["total_target"]), Decimal(target))
        self.assertEqual(data["total_contributions"], count)
        table_target = sum(Decimal(row["total_target"]) for row in data["category_performance"])
        self.assertEqual(table_target, Decimal(target))

    def test_inactive_years_are_excluded_from_every_financial_figure(self):
        self.add_period(self.church, 2024, is_active=False)
        self.client.force_login(self.admin)
        data = self.get_dashboard().json()
        self.assert_figures(data, years=[2025], contributed="100.25", target="1000", count=1)
        self.assertEqual(len(data["recent_contributions"]), 2)

    def test_latest_active_year_wins_when_a_church_has_two(self):
        self.add_period(self.church, 2026, is_active=True)
        self.client.force_login(self.admin)
        data = self.get_dashboard().json()
        self.assert_figures(data, years=[2026], contributed="50", target="200", count=1)
        self.assertEqual(data["total_opening"], "10.00")
        self.assertEqual(data["active_weeks"], [])

    def test_no_active_year_reports_no_period_figures(self):
        FinancialYear.objects.filter(church=self.church).update(is_active=False)
        self.client.force_login(self.admin)
        data = self.get_dashboard().json()
        self.assert_figures(data, years=[], contributed="0", target="0", count=0)
        self.assertEqual(data["category_performance"], [])
        self.assertEqual(data["active_weeks"], [])
        self.assertEqual(data["churches_without_year"], 1)
        self.assertEqual(data["total_members"], 1)
        self.assertEqual(len(data["recent_contributions"]), 1)

    def test_all_church_workspace_uses_each_churchs_own_active_year(self):
        self.add_period(self.church, 2026, is_active=False)
        self.client.force_login(self.superuser)
        data = self.get_dashboard().json()
        self.assert_figures(data, years=[2026, 2025], contributed="601", target="2000", count=2)
        self.assertEqual(len(data["active_weeks"]), 2)
        self.assertEqual(data["churches_without_year"], 0)

        FinancialYear.objects.filter(church=self.other_church).update(is_active=False)
        data = self.get_dashboard().json()
        self.assert_figures(data, years=[2025], contributed="100.25", target="1000", count=1)
        self.assertEqual(data["churches_without_year"], 1)

    def test_dashboard_host_mounts_react_without_embedding_staff_data(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("web_dashboard"))
        self.assertContains(response, 'id="staff-root"')
        self.assertContains(response, reverse("web-api-v1:dashboard"))
        self.assertContains(response, "csrfmiddlewaretoken")
        self.assertNotContains(response, "Sadaka 1")
