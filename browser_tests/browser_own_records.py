"""Smoke-test members reading their own records from the sidebar."""

import os
import uuid
from datetime import date

from django.urls import reverse
from django.utils import timezone

from annual_targets.models import MemberAnnualTarget
from churches.models import ChurchGroup
from contributions.models import Contribution
from jumuiya.models import Jumuiya
from members.models import Member
from notifications.models import Notification
from payments.models import PaymentIntent

from .base import MOBILE, BrowserTestCase, create_church, create_period, create_staff


class OwnRecordsTests(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.page.set_default_timeout(8000)
        self.church = create_church(1)
        self.member = self.create_member("MEMBER", "Asha Mollel", "255700000401")
        self.neighbour = self.create_member("AUDITOR", "Juma Neighbour", "255700000402")
        for year in (2025, 2026):
            self.record_year(year)
        Notification.objects.create(
            church=self.church, title="Harvest Sunday", message="Service starts at 9:00.",
            notification_type="CHURCH_ANNOUNCEMENT", status="SENT", sent_at=timezone.now(),
        )
        PaymentIntent.objects.create(
            church=self.church, member=self.member, category=self.church.contribution_categories.get(),
            financial_year=self.church.financial_years.first(), provider="airtel_money", status="succeeded",
            payer_phone_number="255700000401", amount=20000, idempotency_key=uuid.uuid4(),
            reference="PAY-ASHA", expires_at=timezone.now(),
        )
        self.sign_in(self.member.user)

    def create_member(self, role, name, phone):
        user = create_staff(self.church, role, phone)
        user.full_name = name
        user.save(update_fields=["full_name"])
        member = Member.objects.create(
            user=user, church=self.church, bahasha_number=phone[-3:], approval_status="APPROVED",
            jumuiya=Jumuiya.objects.create(church=self.church, name=f"Jumuiya of {name}"),
            is_baptized=True, baptism_date=date(2001, 4, 15), demographics="Staff note",
        )
        member.church_groups.add(ChurchGroup.objects.create(church=self.church, name=f"Choir of {name}"))
        return member

    def record_year(self, year):
        period, week, category = create_period(self.church, year) if year == 2025 else self.next_year(year)
        shared = {"church": self.church, "financial_year": period, "category": category}
        for member, amount in ((self.member, 20000), (self.neighbour, 99000)):
            MemberAnnualTarget.objects.create(
                member=member, target_amount=amount * 10, contributed_amount=amount, **shared,
            )
            Contribution.objects.create(
                member=member, bahasha_number=member.bahasha_number, contribution_week=week, amount=amount,
                contribution_date=week.sunday_date, source="MANUAL_ENTRY",
                reference_number=f"REF-{member.pk}-{year}", **shared,
            )

    def next_year(self, year):
        """Add a second year that shares the first year's category."""
        period = self.church.financial_years.create(
            year=year, start_date=date(year, 1, 1), end_date=date(year, 12, 31),
        )
        week = self.church.contribution_weeks.create(financial_year=period, week_number=1, sunday_date=date(year, 1, 4))
        return period, week, self.church.contribution_categories.get()

    def snap(self, name):
        """Save a screenshot when SCREENSHOT_DIR is set."""
        if folder := os.getenv("SCREENSHOT_DIR"):
            self.page.screenshot(path=f"{folder}/{name}.png", full_page=True)

    def follow(self, name):
        self.page.get_by_label("Main navigation").get_by_role("link", name=name, exact=True).click()
        self.see(self.page.get_by_role("main").get_by_role("heading", name=name))

    def test_member_reads_each_kind_of_record_from_the_sidebar(self):
        self.open(reverse("web_profile"))
        self.follow("My Membership")
        self.see(self.page.get_by_text("Jumuiya of Asha Mollel"))
        self.see(self.page.get_by_text("Apr 2001"))
        self.assertEqual(self.page.get_by_text("Staff note").count(), 0)
        self.snap("membership")
        self.follow("My Contributions")
        self.see(self.page.get_by_role("cell", name=f"REF-{self.member.pk}-2026"))
        self.assertEqual(self.page.get_by_text(f"REF-{self.neighbour.pk}-2026").count(), 0)
        self.snap("contributions")
        self.follow("My Payments")
        self.see(self.page.get_by_role("cell", name="Airtel Money"))
        self.snap("payments")
        self.follow("My Messages")
        self.see(self.page.get_by_text("Service starts at 9:00."))
        self.snap("messages")

    def test_year_filter_narrows_the_history(self):
        self.open(reverse("web_my_contributions"))
        self.page.get_by_role("combobox", name="Year").select_option("2025")
        self.page.wait_for_url("**?year=2025")
        self.see(self.page.get_by_role("cell", name=f"REF-{self.member.pk}-2025"))
        self.assertEqual(self.page.get_by_text(f"REF-{self.member.pk}-2026").count(), 0)

    def test_pages_fit_a_phone(self):
        self.page.set_viewport_size(MOBILE)
        for route in ("web_my_membership", "web_my_contributions", "web_my_payments", "web_my_messages"):
            with self.subTest(route=route):
                self.open(reverse(route))
                self.see(self.page.get_by_role("main").get_by_role("heading", level=1))
                self.assert_fits_viewport()
                self.snap("phone-" + route)
