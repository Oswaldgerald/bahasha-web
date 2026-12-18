from datetime import date, timedelta
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from churches.models import Church
from contribution_weeks.models import ContributionWeek
from financial_years.models import FinancialYear
from users.models import User
from contributions.forms import ContributionFilterForm
from web.forms import ContributionForm, ExcelUploadForm


class ContributionWeekListTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="WEEK-01",
            church_name="Week Test Church",
        )
        self.user = User.objects.create_user(
            username="week-admin",
            password="strong-test-password",
            full_name="Week Administrator",
            phone_number="255700000041",
            role="ADMIN",
            church=self.church,
        )
        self.financial_year = FinancialYear.objects.create(
            church=self.church,
            year=2026,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        first_sunday = date(2026, 1, 4)
        for offset in range(21):
            ContributionWeek.objects.create(
                church=self.church,
                financial_year=self.financial_year,
                week_number=offset + 1,
                sunday_date=first_sunday + timedelta(days=offset * 7),
            )
        self.client.force_login(self.user)

    def test_week_list_places_most_recent_week_first_and_paginates(self):
        url = reverse("web-api-v1:finance_directory", args=["weeks"])
        self.assertContains(self.client.get(reverse("web_contribution_weeks")), url)
        response = self.client.get(url)

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual((data["pages"], data["start"], data["end"], data["count"]), (2, 1, 20, 21))
        self.assertEqual(data["items"][0]["details"]["number"], 21)

        second_page = self.client.get(
            url,
            {"page": 2},
        )
        self.assertEqual(second_page.json()["items"][0]["details"]["number"], 1)

    @patch("contribution_weeks.querysets.timezone.localdate")
    def test_current_calendar_week_precedes_future_weeks(self, localdate):
        localdate.return_value = date(2026, 10, 9)
        current_week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=40,
            sunday_date=date(2026, 10, 4),
        )
        ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=52,
            sunday_date=date(2026, 12, 27),
        )

        response = self.client.get(reverse("web-api-v1:finance_directory", args=["weeks"]))

        self.assertEqual(response.json()["items"][0]["id"], current_week.pk)

    @patch("contribution_weeks.querysets.timezone.localdate")
    def test_explicitly_active_week_has_highest_priority(self, localdate):
        localdate.return_value = date(2026, 10, 9)
        active_week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=30,
            sunday_date=date(2026, 7, 26),
            is_active=True,
        )
        ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=40,
            sunday_date=date(2026, 10, 4),
        )

        response = self.client.get(reverse("web-api-v1:finance_directory", args=["weeks"]))

        self.assertEqual(response.json()["items"][0]["id"], active_week.pk)

    def test_generation_is_idempotent_and_rejects_a_foreign_year(self):
        endpoint = reverse("web-api-v1:finance_generate")
        form = self.client.get(reverse("web-api-v1:finance_generate_form")).json()
        self.assertTrue(form["fields"]["church"]["disabled"])
        self.assertEqual(form["fields"]["church"]["value"], str(self.church.pk))
        foreign = Church.objects.create(church_code="WEEK-02", church_name="Other Church")
        year = FinancialYear.objects.create(
            church=foreign, year=2026, start_date=self.financial_year.start_date, end_date=self.financial_year.end_date,
        )
        response = self.client.post(endpoint, {"fields": {"church": foreign.pk, "financial_year": year.pk}},
                                    content_type="application/json")
        self.assertEqual(response.status_code, 422)
        expected = ContributionWeek.objects.get(church=self.church, week_number=1).sunday_date
        for count in (31, 0):
            response = self.client.post(endpoint, {"fields": {"financial_year": self.financial_year.pk}},
                                        content_type="application/json")
            self.assertEqual(response.json(), {"message": f"{count} contribution weeks generated."})
        self.assertEqual(ContributionWeek.objects.get(church=self.church, week_number=1).sunday_date, expected)

    def test_activate_and_close_are_scoped_and_csrf_protected(self):
        older, newer = list(ContributionWeek.objects.order_by("week_number")[:2])
        older.is_active = True
        older.save()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        endpoint = reverse("web-api-v1:finance_week_action", args=[newer.pk])
        self.assertEqual(client.post(endpoint, {"action": "activate"}, content_type="application/json").status_code, 403)
        client.get(reverse("web_contribution_weeks"))
        headers = {"X-CSRFToken": client.cookies["csrftoken"].value}
        for action, active in (("activate", True), ("close", False)):
            response = client.post(endpoint, {"action": action}, content_type="application/json", headers=headers)
            self.assertEqual(response.status_code, 200, response.content)
            newer.refresh_from_db()
            self.assertEqual((newer.is_active, newer.is_closed), (active, not active))
        older.refresh_from_db()
        self.assertFalse(older.is_active)


class ContributionWeekDropdownOrderingTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="WEEK-DROPDOWN",
            church_name="Dropdown Test Church",
        )
        self.user = User.objects.create_user(
            username="dropdown-admin",
            password="strong-test-password",
            full_name="Dropdown Administrator",
            phone_number="255700000042",
            role="ADMIN",
            church=self.church,
        )
        self.financial_year = FinancialYear.objects.create(
            church=self.church,
            year=2026,
            start_date=date(2026, 1, 1),
            end_date=date(2026, 12, 31),
        )
        self.active_week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=30,
            sunday_date=date(2026, 7, 26),
            is_active=True,
        )
        self.current_week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=40,
            sunday_date=date(2026, 10, 4),
        )
        self.future_week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=52,
            sunday_date=date(2026, 12, 27),
        )
        self.past_week = ContributionWeek.objects.create(
            church=self.church,
            financial_year=self.financial_year,
            week_number=20,
            sunday_date=date(2026, 5, 17),
        )
        self.client.force_login(self.user)

    @patch("contribution_weeks.querysets.timezone.localdate")
    def test_all_contribution_week_form_choices_use_shared_ordering(self, localdate):
        localdate.return_value = date(2026, 10, 9)

        forms = [
            ContributionForm(request_user=self.user),
            ExcelUploadForm(request_user=self.user),
            ContributionFilterForm(request_user=self.user),
        ]

        expected_ids = [
            self.active_week.id,
            self.current_week.id,
            self.future_week.id,
            self.past_week.id,
        ]
        for form in forms:
            with self.subTest(form=form.__class__.__name__):
                actual_ids = list(
                    form.fields["contribution_week"].queryset.values_list(
                        "id", flat=True
                    )
                )
                self.assertEqual(actual_ids, expected_ids)

    @patch("contribution_weeks.querysets.timezone.localdate")
    def test_weekly_report_dropdown_uses_shared_ordering(self, localdate):
        localdate.return_value = date(2026, 10, 9)

        response = self.client.get(reverse("web_weekly_collection_report"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["weeks"].values_list("id", flat=True)),
            [
                self.active_week.id,
                self.current_week.id,
                self.future_week.id,
                self.past_week.id,
            ],
        )
