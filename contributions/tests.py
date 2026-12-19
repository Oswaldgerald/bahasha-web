from datetime import date
from decimal import Decimal
from io import StringIO

from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from annual_targets.models import MemberAnnualTarget
from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from financial_years.models import FinancialYear
from members.models import Member
from users.models import User
from web.forms import MemberAnnualTargetForm

from .models import Contribution
from .services import contribution_target_key, refresh_target, save_contribution


class ContributionServiceTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="CH-CONTRIB",
            church_name="Contribution Test Church",
        )
        self.admin = User.objects.create_user(
            username="contribution-admin",
            password="strong-test-password",
            full_name="Contribution Administrator",
            phone_number="255700000020",
            role="ADMIN",
            church=self.church,
        )
        member_user = User.objects.create_user(
            username="contribution-member",
            password="strong-test-password",
            full_name="Contribution Member",
            phone_number="255700000021",
            role="MEMBER",
            church=self.church,
        )
        self.member = Member.objects.create(
            user=member_user,
            church=self.church,
            bahasha_number="B-CONTRIB",
            approval_status="APPROVED",
        )
        self.financial_year = FinancialYear.objects.create(
            church=self.church,
            year=2026,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=1,
            sunday_date=date(2026, 1, 4),
        )
        self.category = ContributionCategory.objects.create(
            church=self.church,
            name="Contribution Test Offering",
            code="CONTRIB-TEST",
        )
        self.target = MemberAnnualTarget.objects.create(
            member=self.member,
            church=self.church,
            financial_year=self.financial_year,
            category=self.category,
            target_amount=Decimal("1000.00"),
        )

    def contribution(self, amount="250.00", status="POSTED", reference="TEST-001"):
        return Contribution(
            church=self.church,
            member=self.member,
            financial_year=self.financial_year,
            contribution_week=self.week,
            category=self.category,
            amount=Decimal(amount),
            contribution_date=self.week.sunday_date,
            source="MANUAL_ENTRY",
            status=status,
            reference_number=reference,
            posted_by=self.admin,
        )

    def test_save_derives_bahasha_number_and_recalculates_target(self):
        contribution = save_contribution(self.contribution())

        self.target.refresh_from_db()
        self.assertEqual(contribution.bahasha_number, self.member.bahasha_number)
        self.assertEqual(self.target.contributed_amount, Decimal("250.00"))
        self.assertEqual(self.target.remaining_amount, Decimal("750.00"))

    def test_edit_recalculates_target_without_double_counting(self):
        contribution = save_contribution(self.contribution())
        previous_key = contribution_target_key(contribution)
        contribution.amount = Decimal("400.00")

        save_contribution(contribution, previous_key)

        self.target.refresh_from_db()
        self.assertEqual(self.target.contributed_amount, Decimal("400.00"))

    def test_reversed_contribution_is_removed_from_target_total(self):
        contribution = save_contribution(self.contribution())
        previous_key = contribution_target_key(contribution)
        contribution.status = "REVERSED"

        save_contribution(contribution, previous_key)

        self.target.refresh_from_db()
        self.assertEqual(self.target.contributed_amount, Decimal("0.00"))

    def set_opening(self, amount):
        self.target.opening_amount = Decimal(amount)
        return refresh_target(self.target)

    def assert_target(self, contributed, remaining):
        self.target.refresh_from_db()
        self.assertEqual(self.target.contributed_amount, Decimal(contributed))
        self.assertEqual(self.target.remaining_amount, Decimal(remaining))

    def test_opening_balance_survives_posting_editing_and_reposting(self):
        self.set_opening("100.00")
        contribution = save_contribution(self.contribution())
        self.assert_target("350.00", "650.00")

        key = contribution_target_key(contribution)
        contribution.amount = Decimal("400.00")
        save_contribution(contribution, key)
        self.assert_target("500.00", "500.00")

        save_contribution(contribution, key)
        self.assert_target("500.00", "500.00")

        contribution.status = "REVERSED"
        save_contribution(contribution, key)
        self.assert_target("100.00", "900.00")

    def test_editing_the_opening_balance_replaces_only_the_opening(self):
        save_contribution(self.contribution())
        self.set_opening("100.00")
        self.set_opening("40.00")
        self.assert_target("290.00", "710.00")

    def target_fields(self, **overrides):
        return {"member": self.member.pk, "church": self.church.pk, "financial_year": self.financial_year.pk,
                "category": self.category.pk, "target_amount": "1000.00", "opening_amount": "75.00"} | overrides

    def test_target_created_after_contributions_counts_them_once(self):
        self.target.delete()
        save_contribution(self.contribution())
        form = MemberAnnualTargetForm(self.target_fields())
        self.assertTrue(form.is_valid(), form.errors)
        target = form.save()
        self.assertEqual(target.contributed_amount, Decimal("325.00"))

        form = MemberAnnualTargetForm(self.target_fields(target_amount="2000.00"), instance=target)
        self.assertTrue(form.is_valid(), form.errors)
        self.target = form.save()
        self.assert_target("325.00", "1675.00")

    def test_negative_opening_balance_is_rejected(self):
        form = MemberAnnualTargetForm(self.target_fields(opening_amount="-1"), instance=self.target)
        self.assertIn("opening_amount", form.errors)

    def test_member_details_reports_and_dashboard_agree_on_openings(self):
        self.financial_year.is_active = True
        self.financial_year.save()
        self.set_opening("100.00")
        save_contribution(self.contribution())
        self.client.force_login(self.admin)

        def read(name, args=(), **query):
            response = self.client.get(reverse(f"web-api-v1:{name}", args=args), query)
            self.assertEqual(response.status_code, 200, response.content)
            return response.json()

        profile = read("member_profile", [self.member.pk])
        statement = read("report_member_statement", member=self.member.pk)
        dashboard = read("dashboard")
        totals = [profile["contributed"], profile["targets"][0]["contributed"],
                  statement["total"], statement["targets"][0]["contributed"],
                  read("report_summary")["items"][0]["contributed"],
                  dashboard["total_contributed"], dashboard["category_performance"][0]["total_contributed"]]
        self.assertEqual(totals, ["350.00"] * len(totals))
        openings = [profile["opening_total"], statement["opening"], dashboard["total_opening"]]
        self.assertEqual(openings, ["100.00"] * len(openings))

    def test_opening_audit_lists_unexplained_totals_without_changing_them(self):
        self.set_opening("100.00")
        MemberAnnualTarget.objects.filter(pk=self.target.pk).update(contributed_amount=Decimal("180.00"))
        output = StringIO()
        call_command("audit_opening_balances", stdout=output)
        self.assertIn("unexplained=80.00", output.getvalue())
        self.assertIn("1 annual targets need review.", output.getvalue())
        self.target.refresh_from_db()
        self.assertEqual(self.target.contributed_amount, Decimal("180.00"))

    def test_non_positive_amount_is_rejected(self):
        with self.assertRaises(ValidationError):
            save_contribution(self.contribution(amount="0.00"))

    def test_cross_church_member_is_rejected(self):
        other_church = Church.objects.create(
            church_code="CH-OTHER",
            church_name="Other Church",
        )
        contribution = self.contribution()
        contribution.church = other_church

        with self.assertRaises(ValidationError):
            save_contribution(contribution)

    def test_manual_web_entry_uses_the_shared_contribution_service(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("web-api-v1:contribution_create"),
            {"fields": {
                "church": self.church.id,
                "member": self.member.id,
                "financial_year": self.financial_year.id,
                "contribution_week": self.week.id,
                "category": self.category.id,
                "amount": "125.00",
                "contribution_date": self.week.sunday_date.isoformat(),
                "status": "POSTED",
                "remarks": "Web entry test",
            }},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201, response.content)
        contribution = Contribution.objects.get(reference_number__startswith="MANUAL-")
        self.assertEqual(contribution.source, "MANUAL_ENTRY")
        self.assertEqual(contribution.bahasha_number, self.member.bahasha_number)
        self.target.refresh_from_db()
        self.assertEqual(self.target.contributed_amount, Decimal("125.00"))

    def test_contribution_workspace_combines_entry_and_upload_workflows(self):
        self.client.force_login(self.admin)

        response = self.client.get(reverse("web_contributions"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-mode="records"')
        self.assertContains(response, reverse("web-api-v1:contribution_records"))
        self.assertNotContains(response, 'id="nav-uploads"')

    def test_manual_entry_can_be_submitted_from_contribution_workspace(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse("web-api-v1:contribution_create"),
            {"fields": {
                "church": self.church.id,
                "member": self.member.id,
                "financial_year": self.financial_year.id,
                "contribution_week": self.week.id,
                "category": self.category.id,
                "amount": "175.00",
                "contribution_date": self.week.sunday_date.isoformat(),
                "status": "POSTED",
                "remarks": "Unified workspace entry",
            }},
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201, response.content)
        self.assertEqual(response.json()["redirect"], f"{reverse('web_contributions')}?tab=records")
        contribution = Contribution.objects.get(
            remarks="Unified workspace entry",
        )
        self.assertEqual(contribution.bahasha_number, self.member.bahasha_number)

    def test_workspace_shows_the_selected_upload_form(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("web_contributions"),
            {"tab": "upload"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'data-mode="upload"')
        self.assertContains(response, reverse("web-api-v1:upload_form"))

    def test_workspace_filters_contributions_by_category(self):
        first_contribution = self.contribution(
            reference="FILTER-FIRST",
        )
        save_contribution(first_contribution)
        other_category = ContributionCategory.objects.create(
            church=self.church,
            name="Building Fund",
            code="BUILD-FILTER",
        )
        other_contribution = self.contribution(
            amount="300.00",
            reference="FILTER-SECOND",
        )
        other_contribution.category = other_category
        save_contribution(other_contribution)
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("web-api-v1:contribution_records"),
            {"tab": "records", "category": other_category.id},
        )

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["count"], 1)
        self.assertEqual(data["items"][0]["reference"], "FILTER-SECOND")
        self.assertTrue({"contribution_week", "category", "status"} <= data["fields"].keys())

    def test_edit_recalculates_target_and_blocks_online_payment_changes(self):
        manual = save_contribution(self.contribution(amount="125.00"))
        online = self.contribution(amount="70.00", reference="MOBILE-PAYMENT")
        online.source = "ONLINE_PAYMENT"
        save_contribution(online)
        self.client.force_login(self.admin)
        fields = {"member": self.member.pk, "financial_year": self.financial_year.pk,
                  "contribution_week": self.week.pk, "category": self.category.pk, "amount": "225.00",
                  "contribution_date": self.week.sunday_date.isoformat(), "status": "POSTED"}
        for item, expected in ((manual, 200), (online, 409)):
            response = self.client.post(reverse("web-api-v1:contribution_update", args=[item.pk]),
                                        {"fields": fields}, content_type="application/json")
            self.assertEqual(response.status_code, expected, response.content)
        self.target.refresh_from_db()
        self.assertEqual(self.target.contributed_amount, Decimal("295.00"))
        rows = self.client.get(reverse("web-api-v1:contribution_records")).json()["items"]
        self.assertIsNone(next(row for row in rows if row["id"] == online.pk)["edit_url"])

    def test_malformed_period_filter_never_returns_unfiltered_records(self):
        save_contribution(self.contribution())
        self.client.force_login(self.admin)
        response = self.client.get(reverse("web-api-v1:contribution_records"), {"financial_year": "invalid"})
        self.assertEqual(response.json()["items"], [])
        self.assertIn("financial_year", response.json()["filter_errors"])
