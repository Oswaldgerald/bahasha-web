"""Smoke-test staff forms and the member's own profile."""

import os
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone
from playwright.sync_api import expect

from churches.models import ChurchGroup
from jumuiya.models import Jumuiya
from members.models import Member

from .base import MOBILE, BrowserTestCase, create_church, create_period, create_staff

BEFORE_BIRTH = "The date cannot be before the date of birth."


class StaffFormTests(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.page.set_default_timeout(8000)
        self.church = create_church(1)
        self.admin = create_staff(self.church, "ADMIN", "255700000201")

    def snap(self, name):
        """Save a screenshot when SCREENSHOT_DIR is set."""
        if folder := os.getenv("SCREENSHOT_DIR"):
            self.page.screenshot(path=f"{folder}/{name}.png", full_page=True)

    def visit(self, route, user=None):
        self.sign_in(user or self.admin)
        self.assertEqual(self.open(reverse(route)).status, 200)

    def choose(self, field, option):
        control = self.page.locator(".form-field", has=self.page.locator(f"#{field}")).locator(".choices")
        control.click()
        control.locator(".choices__list--dropdown").get_by_role("option", name=option).click()

    def proceed(self):
        self.page.get_by_role("button", name="Continue").click()

    def see_step(self, title):
        self.see(self.page.get_by_role("heading", name=title))

    def fill_personal_details(self, phone):
        self.page.locator("#member-full_name").fill("Neema Test")
        self.page.locator("#member-phone_number").fill(phone)

    def test_jumuiya_can_be_created(self):
        self.visit("web_jumuiya_create")
        self.page.locator("#config-name").fill("Amani")
        self.page.get_by_role("button", name="Save").click()
        self.page.wait_for_url("**" + reverse("web_jumuiya"))
        self.assertTrue(Jumuiya.objects.filter(church=self.church, name="Amani").exists())

    def test_contribution_year_filter_loads_its_weeks(self):
        create_period(self.church, 2026)
        self.visit("web_contributions")
        self.choose("contribution-financial_year", "2026")
        expect(self.page.locator("#contribution-contribution_week option")).to_have_count(2)
        expect(self.page.get_by_role("alert")).to_have_count(0)

    def test_add_member_reports_errors_on_the_current_step(self):
        self.visit("web_member_create")
        self.fill_personal_details("700000201")
        self.proceed()
        self.see(self.page.get_by_text("Phone number already exists."))
        self.see_step("Personal Details")
        self.snap("step-error")
        self.page.get_by_role("button", name="4. Residence").click()
        self.see(self.page.get_by_text("Phone number already exists."))
        self.see_step("Personal Details")

    def test_birth_dates_stop_at_today(self):
        self.visit("web_member_create")
        self.fill_personal_details("700000202")
        today = timezone.localdate()
        self.page.get_by_role("button", name="Open calendar: Date of birth").click()
        years = self.page.locator(".date-calendar select").last.locator("option").all_text_contents()
        self.assertEqual(max(int(year) for year in years), today.year)
        self.snap("calendar")
        self.page.get_by_role("button", name="Close calendar").click()
        birth = self.page.locator("#member-date_of_birth")
        birth.fill((today + timedelta(days=1)).strftime("%d/%m/%Y"))
        self.see(self.page.get_by_text("The date cannot be in the future."))
        self.proceed()
        self.see_step("Personal Details")

    def test_dates_are_checked_while_they_are_entered(self):
        self.visit("web_member_create")
        self.fill_personal_details("700000202")
        problem = self.page.locator(".date-field-problem")
        birth = self.page.locator("#member-date_of_birth")
        birth.press_sequentially("31/02/20")
        expect(problem).to_have_text("")
        birth.press_sequentially("00")
        expect(problem).to_have_text("Enter a valid date (DD/MM/YYYY).")
        birth.fill("01/01/2000")
        expect(problem).to_have_text("")
        self.proceed()
        self.see_step("Church Information")
        self.page.locator("#member-bahasha_number").fill("1002")
        self.choose("member-is_baptized", "Yes")
        baptism = self.page.locator("#member-baptism_date")
        baptism.fill("31/12/1999")
        expect(problem).to_have_text(BEFORE_BIRTH)
        self.snap("date-problem")
        self.proceed()
        self.see_step("Church Information")
        baptism.fill("05/05/2005")
        expect(problem).to_have_text("")
        self.page.get_by_role("button", name="Back").click()
        birth.fill("01/01/2010")
        self.proceed()
        self.see_step("Church Information")
        self.see(self.page.get_by_text(BEFORE_BIRTH))
        expect(self.page.get_by_text(BEFORE_BIRTH)).to_have_count(1)
        baptism.fill("05/05/2015")
        expect(self.page.get_by_text(BEFORE_BIRTH)).to_have_count(0)
        self.proceed()
        self.see_step("Education and Work")

    def test_member_is_added_with_church_groups_and_education(self):
        for name in ("Tehama", "Vijana"):
            ChurchGroup.objects.create(church=self.church, name=name)
        self.visit("web_member_create")
        self.fill_personal_details("700000202")
        self.proceed()
        self.see_step("Church Information")
        self.page.locator("#member-bahasha_number").fill("1001")
        tehama = self.page.get_by_role("checkbox", name="Tehama")
        expect(tehama).to_have_count(0)
        self.choose("member-volunteer_interest", "Yes")
        tehama.check()
        self.snap("groups")
        self.assert_fits_viewport()
        self.proceed()
        self.see_step("Education and Work")
        self.choose("member-education", "Diploma")
        self.snap("education")
        self.proceed()
        self.see_step("Residence")
        self.proceed()
        self.page.locator("#member-username").fill("neema.test")
        self.page.locator("#member-password").fill("synthetic-Pass-2026")
        self.page.get_by_role("button", name="Save Member").click()
        self.see(self.page.get_by_text("Tehama"))
        member = Member.objects.get(user__username="neema.test")
        self.assertEqual((member.education, member.volunteer_interest), ("Diploma", True))
        self.assertQuerySetEqual(member.church_groups.values_list("name", flat=True), ["Tehama"])
        self.open(reverse("web_member_edit", args=[member.pk]) + "#church-membership")
        expect(self.page.get_by_role("checkbox", name="Tehama")).to_be_checked()
        expect(self.page.get_by_role("checkbox", name="Vijana")).not_to_be_checked()

    def clear(self, field):
        self.page.locator(".form-field", has=self.page.locator(f"#{field}")).locator(".choices__button").click()

    def test_dependent_fields_follow_their_answers(self):
        self.visit("web_member_create")
        self.fill_personal_details("700000202")
        self.proceed()
        self.see_step("Church Information")
        for question, detail in (("is_baptized", "baptism_date"), ("is_confirmed", "confirmation_date")):
            answer, date = f"member-{question}", self.page.locator(f"#member-{detail}")
            expect(date).to_have_count(0)
            self.choose(answer, "Yes")
            self.see(date)
            self.choose(answer, "No")
            expect(date).to_have_count(0)
            self.choose(answer, "Yes")
            self.see(date)
            self.clear(answer)
            expect(date).to_have_count(0)
            expect(self.page.locator(f"#{answer}")).to_have_value("")
        expect(self.page.get_by_text("Unknown")).to_have_count(0)
        self.snap("skip-logic")

    def test_saved_groups_survive_without_a_volunteering_yes(self):
        group = ChurchGroup.objects.create(church=self.church, name="Tehama")
        member = Member.objects.create(
            user=create_staff(self.church, "MEMBER", "255700000204"), church=self.church,
            bahasha_number="BT-3", approval_status="APPROVED",
        )
        member.church_groups.add(group)
        self.sign_in(self.admin)
        self.open(reverse("web_member_edit", args=[member.pk]) + "#church-membership")
        self.see(self.page.get_by_text("This member stays in Tehama."))
        self.snap("kept-groups")
        self.choose("member-volunteer_interest", "Yes")
        expect(self.page.get_by_role("checkbox", name="Tehama")).to_be_checked()
        self.choose("member-volunteer_interest", "No")
        for title in ("Education and Work", "Residence", "Login Details"):
            self.proceed()
            self.see_step(title)
        self.page.get_by_role("button", name="Save Member").click()
        self.page.wait_for_url("**" + reverse("web_member_detail", args=[member.pk]))
        member.refresh_from_db()
        self.assertIs(member.volunteer_interest, False)
        self.assertQuerySetEqual(member.church_groups.all(), [group])

    def test_annual_target_explains_missing_setup(self):
        self.visit("web_annual_target_create")
        self.see(self.page.get_by_text("This church has no financial years yet."))
        self.snap("annual-target")
        self.page.get_by_role("link", name="Add a financial year").click()
        self.page.wait_for_url("**" + reverse("web_financial_year_create"))

    def test_member_changes_their_email_with_their_password(self):
        user = create_staff(self.church, "MEMBER", "+255700000205")
        user.set_password("Synthetic-Pass-2026")
        user.save()
        Member.objects.create(user=user, church=self.church, bahasha_number="BT-4", approval_status="APPROVED")
        self.visit("web_profile", user)
        self.page.locator("#account-email").fill("member@example.com")
        self.page.get_by_role("button", name="Save Changes").click()
        self.see(self.page.get_by_text("Enter your current password to change your email."))
        self.page.locator("#account-current_password").fill("Synthetic-Pass-2026")
        self.page.get_by_role("button", name="Save Changes").click()
        self.see(self.page.get_by_text("Profile saved."))
        expect(self.page.locator("#account-current_password")).to_have_value("")
        user.refresh_from_db()
        self.assertEqual(user.email, "member@example.com")
        self.snap("profile-email")

    def test_rejected_before_is_shown_in_the_approval_queue(self):
        Member.objects.create(
            user=create_staff(self.church, "MEMBER", "+255700000206"), church=self.church, bahasha_number="BT-5",
            approval_status="PENDING", is_active=False, last_rejected_at=timezone.now(),
        )
        self.visit("web_member_approvals")
        self.see(self.page.get_by_text("Rejected before"))
        self.snap("rejected-before")

    def test_member_updates_their_own_details(self):
        user = create_staff(self.church, "MEMBER", "255700000203")
        member = Member.objects.create(
            user=user, church=self.church, bahasha_number="BT-2", approval_status="APPROVED", education="Standard 7",
        )
        self.visit("web_profile", user)
        expect(self.page.locator("#account-education")).to_have_value("Standard 7")
        self.choose("account-education", "Degree")
        self.page.locator("#account-residence_area").fill("Sinza")
        self.page.get_by_role("button", name="Save Details").click()
        self.see(self.page.get_by_text("Details saved."))
        self.snap("profile")
        self.page.set_viewport_size(MOBILE)
        self.visit("web_profile", user)
        expect(self.page.locator("#account-residence_area")).to_have_value("Sinza")
        self.snap("profile-mobile")
        self.assert_fits_viewport()
        member.refresh_from_db()
        self.assertEqual((member.education, member.residence_area), ("Degree", "Sinza"))
