from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse

from annual_targets.models import MemberAnnualTarget
from categories.models import ContributionCategory
from churches.models import Church
from financial_years.models import FinancialYear
from members.models import Member
from users.models import User
from web.forms import MemberAnnualTargetForm


class MemberAnnualTargetTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="CH-001",
            church_name="Test Church",
        )
        user = User.objects.create_user(
            username="member",
            password="strong-test-password",
            full_name="Test Member",
            phone_number="255700000003",
            role="MEMBER",
            church=self.church,
        )
        self.member = Member.objects.create(
            user=user,
            church=self.church,
            bahasha_number="B-001",
            approval_status="APPROVED",
        )
        self.financial_year = FinancialYear.objects.create(
            church=self.church,
            year=2026,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.category = ContributionCategory.objects.create(
            church=self.church,
            name="Weekly Offering",
            code="WEEKLY",
        )

    def test_save_calculates_remaining_amount_and_percentage(self):
        target = MemberAnnualTarget.objects.create(
            member=self.member,
            church=self.church,
            financial_year=self.financial_year,
            category=self.category,
            target_amount=Decimal("1000.00"),
            contributed_amount=Decimal("250.00"),
        )

        self.assertEqual(target.remaining_amount, Decimal("750.00"))
        self.assertEqual(target.completion_percentage, Decimal("25.00"))

    def pledge_form(self, **overrides):
        data = {
            "member": self.member.pk,
            "church": self.church.pk,
            "financial_year": self.financial_year.pk,
            "category": self.category.pk,
            "opening_amount": "0",
            "weekly_amount": "1000",
            "confirm_weekly_amount": "on",
        }
        return MemberAnnualTargetForm(data | overrides)

    def test_weekly_pledge_uses_actual_sundays_in_the_year(self):
        self.financial_year.start_date = date(2023, 1, 1)
        self.financial_year.end_date = date(2023, 12, 31)
        self.financial_year.save()
        form = self.pledge_form()
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().target_amount, Decimal("53000.00"))

    def test_weekly_pledge_requires_confirmation(self):
        form = self.pledge_form(confirm_weekly_amount="")
        self.assertIn("confirm_weekly_amount", form.errors)

    def test_weekly_pledge_rejects_annual_category_and_mixed_amounts(self):
        self.category.frequency = "ANNUAL"
        self.category.save()
        self.assertIn("weekly_amount", self.pledge_form().errors)
        self.assertIn("weekly_amount", self.pledge_form(target_amount="100").errors)

    def test_annual_pledge_can_still_be_saved_directly(self):
        form = self.pledge_form(weekly_amount="", target_amount="10000")
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().target_amount, Decimal("10000.00"))

    def test_finance_api_prefills_members_and_saves_exact_weekly_pledges(self):
        admin = User.objects.create_user(username="pledge-admin", full_name="Pledge Admin",
                                         phone_number="255700000034", role="FINANCE_OFFICER", church=self.church)
        self.client.force_login(admin)
        form_url = reverse("web-api-v1:finance_create_form", args=["annual-targets"])
        options = self.client.get(form_url, {"member": self.member.pk}).json()
        self.assertEqual(options["fields"]["member"]["value"], str(self.member.pk))
        sundays = options["sundays"][str(self.financial_year.pk)]
        self.assertEqual(sundays, 52)
        post_url = reverse("web-api-v1:finance_create", args=["annual-targets"])
        fields = {"member": self.member.pk, "financial_year": self.financial_year.pk,
                  "category": self.category.pk, "weekly_amount": "1000.25", "opening_amount": "10.00"}
        invalid = self.client.post(post_url, {"fields": fields}, content_type="application/json")
        self.assertEqual(invalid.status_code, 422)
        self.assertIn("confirm_weekly_amount", invalid.json()["errors"])
        saved = self.client.post(post_url, {"fields": fields | {"confirm_weekly_amount": True}}, content_type="application/json")
        self.assertEqual(saved.status_code, 201, saved.content)
        row = self.client.get(post_url, {"q": self.member.bahasha_number}).json()["items"][0]
        self.assertEqual(row["details"]["target"], "52013.00")
        self.assertEqual(row["details"]["remaining"], "52003.00")

    def test_finance_api_separates_category_and_finance_permissions(self):
        endpoint = reverse("web-api-v1:finance_directory", args=["annual-targets"])
        self.assertEqual(self.client.get(endpoint).status_code, 401)
        self.client.force_login(self.member.user)
        self.assertEqual(self.client.get(endpoint).status_code, 403)
        self.member.user.role = "FINANCE_OFFICER"
        self.member.user.save(update_fields=["role"])
        self.assertEqual(self.client.get(endpoint).status_code, 200)
        self.assertEqual(self.client.get(reverse("web-api-v1:finance_directory", args=["categories"])).status_code, 403)


class MissingFinanceSetupTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="MISS-1", church_name="New Church")
        self.url = reverse("web-api-v1:finance_create_form", args=["annual-targets"])

    def missing_for(self, role):
        user = User.objects.create_user(
            username=role.lower(), full_name=role, phone_number="255700000009", role=role, church=self.church,
        )
        self.client.force_login(user)
        return self.client.get(self.url).json()["missing"]

    def test_administrator_is_linked_to_every_missing_record(self):
        missing = self.missing_for("ADMIN")
        self.assertEqual(missing["financial_year"]["url"], reverse("web_financial_year_create"))
        self.assertEqual(missing["category"]["url"], reverse("web_category_create"))
        self.assertEqual(missing["member"]["url"], reverse("web_member_create"))

    def test_finance_officer_gets_links_only_to_permitted_pages(self):
        missing = self.missing_for("FINANCE_OFFICER")
        self.assertEqual(missing["financial_year"]["url"], reverse("web_financial_year_create"))
        self.assertIsNone(missing["category"]["url"])

    def test_existing_records_are_not_reported(self):
        FinancialYear.objects.create(
            church=self.church, year=2026, start_date=date(2026, 1, 1), end_date=date(2026, 12, 31),
        )
        self.assertNotIn("financial_year", self.missing_for("ADMIN"))
