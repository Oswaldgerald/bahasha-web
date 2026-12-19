"""Smoke-test the staff dashboard's rendered states."""

from decimal import Decimal

from django.urls import reverse
from playwright.sync_api import expect

from annual_targets.models import MemberAnnualTarget
from contributions.models import Contribution
from contributions.services import refresh_target, save_contribution
from members.models import Member
from users.models import User

from .base import MOBILE, BrowserTestCase, create_church, create_period, create_staff


class DashboardDisplayTests(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.church = create_church(1)
        self.officer = create_staff(self.church, "FINANCE_OFFICER", "255700000101")

    def populate(self):
        """Add one pledge with an opening balance and one posted contribution."""
        period, week, category = create_period(self.church, 2026)
        account = User.objects.create_user(
            username="browser-member", full_name="Browser Member",
            phone_number="255700000102", role="MEMBER", church=self.church,
        )
        member = Member.objects.create(
            user=account, church=self.church, bahasha_number="BT-1", approval_status="APPROVED",
        )
        refresh_target(MemberAnnualTarget(
            member=member, church=self.church, financial_year=period, category=category,
            target_amount=Decimal("1000.00"), opening_amount=Decimal("100.00"),
        ))
        save_contribution(Contribution(
            member=member, church=self.church, financial_year=period, contribution_week=week,
            category=category, amount=Decimal("250.00"), contribution_date=week.sunday_date,
            source="MANUAL_ENTRY", status="POSTED", reference_number="BT-1", posted_by=self.officer,
        ))

    def open_dashboard(self, user):
        self.sign_in(user)
        response = self.open(reverse("web_dashboard"))
        self.assertEqual(response.status, 200)
        self.see(self.page.get_by_role("heading", name="Workspace overview"))

    def section(self, name):
        return self.page.get_by_role("region", name=name, exact=True).first

    def test_populated_dashboard_labels_its_reporting_period(self):
        self.populate()
        self.open_dashboard(self.officer)
        summary = self.section("Collection summary")
        for text in ("Financial year 2026", "350", "1,000", "35%",
                     "1 posted contribution, plus TZS 100 in opening balances"):
            expect(summary).to_contain_text(text)
        expect(self.section("Active period")).to_contain_text("Week 1")
        expect(self.section("Category performance")).to_contain_text("Sadaka")
        expect(self.section("Recent contributions")).to_contain_text("All years")

    def test_empty_dashboard_explains_missing_setup(self):
        self.open_dashboard(self.officer)
        summary = self.section("Collection summary")
        expect(summary).to_contain_text("No active financial year")
        expect(summary).to_contain_text("1 church has no active financial year")
        expect(self.section("Active period")).to_contain_text("No active week")
        self.see(self.page.get_by_text("No annual targets yet"))
        self.see(self.page.get_by_text("No posted contributions yet."))

    def test_mobile_dashboard_fits_the_screen(self):
        self.populate()
        self.page.set_viewport_size(MOBILE)
        self.open_dashboard(self.officer)
        self.see(self.section("Category performance"))
        self.assert_fits_viewport()

    def test_auditors_see_figures_without_finance_actions(self):
        self.populate()
        self.open_dashboard(create_staff(self.church, "AUDITOR", "255700000103"))
        expect(self.section("Collection summary")).to_contain_text("350")
        for name in ("Record Contribution", "Manage periods", "View annual targets"):
            expect(self.page.get_by_role("link", name=name)).to_have_count(0)
        expect(self.page.get_by_role("heading", name="Recent uploads")).to_have_count(0)

    def test_members_cannot_open_the_staff_dashboard(self):
        self.sign_in(create_staff(self.church, "MEMBER", "255700000104"))
        self.assertEqual(self.open(reverse("web_dashboard")).status, 403)
        expect(self.page.locator("#staff-root")).to_have_count(0)
