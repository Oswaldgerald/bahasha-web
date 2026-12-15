from datetime import date
from decimal import Decimal

from django.test import TestCase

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
            "contributed_amount": "0",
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
