"""Test the pages where members read the records kept about them."""

import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from annual_targets.models import MemberAnnualTarget
from categories.models import ContributionCategory
from churches.models import Church, ChurchGroup
from contribution_weeks.models import ContributionWeek
from contributions.models import Contribution
from financial_years.models import FinancialYear
from jumuiya.models import Jumuiya
from members.models import Member
from notifications.models import Notification
from payments.models import PaymentAllocation, PaymentIntent
from users.models import User

PAGES = ("web_my_membership", "web_my_contributions", "web_my_payments", "web_my_messages")
ENDPOINTS = ("my_membership", "my_contributions", "my_payments", "my_messages")


class OwnRecordsTestCase(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="OWN-1", church_name="Own Church")
        self.category = ContributionCategory.objects.create(church=self.church, name="Ahadi")
        self.weeks = {year: self.create_week(year) for year in (2025, 2026)}
        self.member = self.create_member(1)
        self.neighbour = self.create_member(2)
        self.client.force_login(self.member.user)

    def create_user(self, number, role="MEMBER"):
        return User.objects.create_user(
            username=f"own-{number}", full_name=f"Own Member {number}", role=role,
            phone_number=f"+25570040000{number}", church=self.church,
        )

    def create_member(self, number, role="MEMBER"):
        return Member.objects.create(
            user=self.create_user(number, role), church=self.church, bahasha_number=f"OWN-{number}",
            approval_status="APPROVED", demographics="Staff note", last_rejected_at=timezone.now(),
        )

    def create_week(self, year):
        period = FinancialYear.objects.create(
            church=self.church, year=year, start_date=date(year, 1, 1), end_date=date(year, 12, 31),
        )
        return ContributionWeek.objects.create(
            church=self.church, financial_year=period, week_number=1, sunday_date=date(year, 1, 4),
        )

    def contribute(self, member, amount, reference, year=2026, status="POSTED"):
        week = self.weeks[year]
        return Contribution.objects.create(
            church=self.church, member=member, bahasha_number=member.bahasha_number,
            financial_year=week.financial_year, contribution_week=week, category=self.category,
            amount=amount, contribution_date=week.sunday_date, source="MANUAL_ENTRY",
            reference_number=reference, status=status, posted_by=self.neighbour.user,
        )

    def pledge(self, member, amount, year=2026, opening=0):
        return MemberAnnualTarget.objects.create(
            church=self.church, member=member, financial_year=self.weeks[year].financial_year,
            category=self.category, target_amount=amount, opening_amount=opening, contributed_amount=opening,
        )

    def pay(self, member, reference):
        intent = PaymentIntent.objects.create(
            church=self.church, member=member, category=self.category,
            financial_year=self.weeks[2026].financial_year, provider="airtel_money",
            payer_phone_number=member.user.phone_number, amount=500, idempotency_key=uuid.uuid4(),
            reference=reference, failure_code="PROVIDER-SECRET", expires_at=timezone.now() + timedelta(hours=1),
        )
        PaymentAllocation.objects.create(payment_intent=intent, contribution_week=self.weeks[2026], amount=500)

    def fetch(self, endpoint, **params):
        response = self.client.get(reverse(f"web-api-v1:{endpoint}"), params)
        self.assertEqual(response.status_code, 200)
        return response.json()


class OwnRecordsContentTests(OwnRecordsTestCase):
    def test_membership_shows_details_without_staff_notes(self):
        self.member.jumuiya = Jumuiya.objects.create(church=self.church, name="Amani")
        self.member.baptism_date = date(2001, 4, 15)
        self.member.is_baptized = True
        self.member.save()
        self.member.church_groups.add(ChurchGroup.objects.create(church=self.church, name="Kwaya"))
        data = self.fetch("my_membership")
        self.assertEqual((data["bahasha_number"], data["jumuiya"], data["groups"]), ("OWN-1", "Amani", ["Kwaya"]))
        self.assertEqual((data["profile"]["baptism_date"], data["profile"]["is_baptized"]), ("2001-04-15", True))
        self.assertNotIn("demographics", data)
        self.assertNotIn("last_rejected_at", data)

    def test_totals_count_posted_amounts_and_history_shows_every_status(self):
        self.pledge(self.member, 1000, opening=100)
        self.contribute(self.member, 200, "A-1")
        self.contribute(self.member, 50, "A-2", status="REVERSED")
        data = self.fetch("my_contributions")
        self.assertEqual(Decimal(data["contributed"]), 300)
        self.assertEqual((data["posted_count"], data["count"]), (1, 2))
        self.assertEqual({row["status_label"] for row in data["items"]}, {"Posted", "Reversed"})
        self.assertNotIn("posted_by", data["items"][0])

    def test_year_filter_offers_only_years_with_records(self):
        self.contribute(self.member, 200, "B-1", year=2025)
        self.assertEqual(self.fetch("my_contributions")["years"], [2025])
        self.pledge(self.member, 1000)
        data = self.fetch("my_contributions", year="2026")
        self.assertEqual((data["years"], data["year"], data["items"]), ([2026, 2025], 2026, []))
        self.assertIsNone(self.fetch("my_contributions", year="1999")["year"])

    def test_long_histories_are_split_into_pages(self):
        for number in range(21):
            self.contribute(self.member, 10, f"P-{number}")
        first, second = self.fetch("my_contributions"), self.fetch("my_contributions", page="2")
        self.assertEqual((len(first["items"]), len(second["items"]), second["pages"]), (20, 1, 2))
        self.assertEqual(Decimal(second["contributed"]), 210)

    def test_payments_leave_out_provider_diagnostics(self):
        self.pay(self.member, "PAY-1")
        response = self.client.get(reverse("web-api-v1:my_payments"))
        self.assertEqual(response.json()["items"][0]["weeks"], [1])
        self.assertNotContains(response, "PROVIDER-SECRET")

    def test_messages_are_sent_ones_for_the_members_church_and_role(self):
        other = Church.objects.create(church_code="OWN-2", church_name="Other Church")
        for title, church, role, status in (
            ("Everyone", self.church, None, "SENT"), ("Members", self.church, "MEMBER", "SENT"),
            ("Draft", self.church, None, "DRAFT"), ("Auditors", self.church, "AUDITOR", "SENT"),
            ("Elsewhere", other, None, "SENT"),
        ):
            Notification.objects.create(
                church=church, title=title, message=title, target_role=role, status=status,
                notification_type="REMINDER", sent_at=timezone.now(),
            )
        titles = [row["title"] for row in self.fetch("my_messages")["items"]]
        self.assertCountEqual(titles, ["Everyone", "Members"])


class OwnRecordsAccessTests(OwnRecordsTestCase):
    def test_another_members_records_never_appear(self):
        self.contribute(self.neighbour, 900, "N-1")
        self.pledge(self.neighbour, 9000)
        self.pay(self.neighbour, "N-PAY")
        guesses = {
            "member": self.neighbour.pk, "member_id": self.neighbour.pk,
            "id": self.neighbour.public_id, "user": self.neighbour.user_id, "year": "2026",
        }
        self.assertEqual(self.fetch("my_membership", **guesses)["bahasha_number"], "OWN-1")
        data = self.fetch("my_contributions", **guesses)
        self.assertEqual((data["items"], data["targets"], data["years"], data["contributed"]), ([], [], [], "0"))
        self.assertEqual(self.fetch("my_payments", **guesses)["items"], [])

    def test_member_cannot_open_staff_copies_of_member_records(self):
        for pk in (self.member.pk, self.neighbour.pk):
            for route in ("web-api-v1:member_profile", "web_member_detail", "web_member_card"):
                with self.subTest(route=route, pk=pk):
                    self.assertEqual(self.client.get(reverse(route, args=[pk])).status_code, 403)
        statement = reverse("web-api-v1:report_member_statement")
        self.assertEqual(self.client.get(statement, {"member": self.neighbour.pk}).status_code, 403)

    def test_records_are_read_only(self):
        for name in ENDPOINTS:
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(f"web-api-v1:{name}")).status_code, 405)

    def test_sign_in_is_required(self):
        self.client.logout()
        for page, endpoint in zip(PAGES, ENDPOINTS, strict=True):
            with self.subTest(page=page):
                self.assertRedirects(self.client.get(reverse(page)), f"{reverse('login')}?next={reverse(page)}")
                self.assertEqual(self.client.get(reverse(f"web-api-v1:{endpoint}")).status_code, 401)

    def test_accounts_without_a_member_record_have_no_records(self):
        self.client.force_login(self.create_user(3, "ADMIN"))
        for page, endpoint in zip(PAGES, ENDPOINTS, strict=True):
            with self.subTest(page=page):
                self.assertEqual(self.client.get(reverse(page)).status_code, 404)
                self.assertEqual(self.client.get(reverse(f"web-api-v1:{endpoint}")).status_code, 404)

    def test_sidebar_lists_own_records_for_members_and_staff_who_are_members(self):
        def groups():
            return [group["key"] for group in self.fetch("account_session")["navigation"]]

        self.assertEqual(groups(), ["own-records"])
        for page in PAGES:
            self.assertEqual(self.client.get(reverse(page)).status_code, 200)
        self.client.force_login(self.create_member(4, "AUDITOR").user)
        self.assertIn("own-records", groups())
        self.assertIn("reports", groups())
