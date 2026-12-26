"""Smoke-test the public registration wizard."""

import os
import re

from django.core import mail
from django.test import override_settings
from django.urls import reverse
from playwright.sync_api import expect

from churches.models import ChurchGroup
from jumuiya.models import Jumuiya
from members.models import Member
from users.models import User

from .base import MOBILE, BrowserTestCase, create_church

EDUCATION = "Education & work"


class LookupWithoutEmailTests(BrowserTestCase):
    @override_settings(APPLICATION_EMAIL_VERIFICATION=False)
    def test_search_stays_on_registration_when_email_is_unavailable(self):
        self.open(reverse("member_registration"))
        self.page.get_by_role("tab", name="Existing Member").click()
        url = self.page.url
        self.page.locator("#lookup-number").fill("B3124")
        self.page.get_by_role("button", name="Search membership").click()
        expect(self.page.get_by_role("alert")).to_contain_text("Email verification is unavailable")
        expect(self.page).to_have_url(url)
        self.see(self.page.get_by_role("link", name="Sign in to check"))


@override_settings(
    APPLICATION_EMAIL_VERIFICATION=True,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ApplicationVerificationTests(BrowserTestCase):
    def test_bahasha_search_opens_verified_result_without_leaving_registration(self):
        church = create_church(1)
        user = User.objects.create_user(
            username="email-member", full_name="Email Member", phone_number="+255712000001",
            email="member@example.com", church=church,
        )
        Member.objects.create(
            user=user, church=church, bahasha_number="B3124", approval_status="APPROVED", is_active=True,
        )
        self.page.set_viewport_size(MOBILE)
        self.open(reverse("member_registration"))
        self.page.get_by_role("tab", name="Existing Member").click()
        self.page.locator("#lookup-number").fill("b3124")
        search = self.page.get_by_role("button", name="Search membership")
        results = self.page.get_by_role("list", name="Membership search results")
        with self.page.expect_response(lambda response: response.url.endswith("/application/email-code/")):
            search.click()
        expect(results).to_have_count(0)
        code = re.search(r"\b[0-9]{12}\b", mail.outbox[0].body).group()
        self.page.locator("#application-code").fill(code)
        search.click()
        expect(results).to_contain_text("B3124")
        expect(results).to_contain_text("Approved")
        expect(results).to_contain_text("Active")
        results.get_by_role("button", name="Edit information").click()
        self.page.locator("#application-occupation").fill("Teacher")
        self.page.get_by_role("button", name="Continue").click()
        self.page.get_by_role("button", name="Save changes").click()
        self.see(self.page.get_by_text("Details saved."))
        self.assertEqual(Member.objects.get(user=user).occupation, "Teacher")
        self.assert_fits_viewport()
        self.page.locator("#lookup-number").fill("B3125")
        expect(results).to_have_count(0)

    def test_pending_applicant_can_request_and_enter_email_code_on_mobile(self):
        church = create_church(1)
        user = User.objects.create_user(
            username="email-applicant", full_name="Email Applicant", phone_number="+255712000001",
            email="applicant@example.com", church=church, is_active=False,
        )
        Member.objects.create(
            user=user, church=church, bahasha_number="101", approval_status="PENDING", is_active=False,
        )
        self.page.set_viewport_size(MOBILE)
        self.open(reverse("member_registration"))
        self.page.get_by_role("tab", name="Existing Member").click()
        self.page.get_by_role("radio", name="Phone number").check()
        self.page.locator("#lookup-number").fill("0712000001")
        self.see(self.page.get_by_role("radio", name="Church office"))
        self.page.clock.install()
        with self.page.expect_response(lambda response: response.url.endswith("/application/email-code/")):
            self.page.get_by_role("button", name="Send code by email").click()
        expect(self.page.get_by_role("button", name="Resend code in")).to_be_disabled()
        self.see(self.page.get_by_text("Codes are sent at most once a minute"))
        self.page.clock.run_for(61_000)
        expect(self.page.get_by_role("button", name="Resend code by email")).to_be_enabled()
        code = re.search(r"\b[0-9]{12}\b", mail.outbox[0].body).group()
        self.page.locator("#application-code").fill(code)
        self.page.get_by_role("button", name="Verify and check status").click()
        self.see(self.page.get_by_role("button", name="Edit information"))
        self.assert_fits_viewport()


class RegistrationWizardTests(BrowserTestCase):
    def setUp(self):
        super().setUp()
        for index, name in ((1, "Amani"), (2, "Upendo")):
            church = create_church(index)
            Jumuiya.objects.create(church=church, name=name)
            ChurchGroup.objects.create(church=church, name=f"Tehama {index}")
        self.open(reverse("member_registration"))

    def proceed(self):
        self.page.get_by_role("button", name="Continue").click()

    def see_step(self, title):
        self.see(self.page.locator(".reg-panel:not([hidden]) legend").filter(has_text=title))

    def picker(self, name):
        return self.page.locator(".reg-field", has=self.page.locator(f"#id_{name}")).locator(".choices")

    def choose(self, name, option):
        self.picker(name).click()
        self.picker(name).get_by_role("option", name=option).click()

    def reach_church_step(self):
        self.page.locator("#id_full_name").fill("Neema Test")
        self.proceed()
        self.see_step("Church information")

    def reach_education_step(self):
        self.reach_church_step()
        self.choose("church", "Test Church 1")
        self.choose("jumuiya", "Amani")
        self.proceed()
        self.see_step(EDUCATION)

    def test_required_answers_block_the_next_step(self):
        self.proceed()
        self.see_step("Taarifa Binafsi")

    def test_back_keeps_earlier_answers(self):
        self.reach_church_step()
        self.page.get_by_role("button", name="Back").click()
        self.see_step("Taarifa Binafsi")
        expect(self.page.locator("#id_full_name")).to_have_value("Neema Test")

    def test_skip_clears_optional_answers_and_moves_on(self):
        self.reach_education_step()
        workplace = self.page.locator("#id_workplace")
        workplace.fill("Synthetic Workplace")
        self.page.get_by_role("button", name="Skip for now").click()
        expect(self.page.locator("#id_phone_number")).to_be_visible()
        self.page.get_by_role("button", name="Back").click()
        self.see_step(EDUCATION)
        expect(workplace).to_have_value("")

    def test_changing_church_replaces_the_jumuiya_options(self):
        self.reach_church_step()
        self.choose("church", "Test Church 1")
        self.choose("jumuiya", "Amani")
        self.choose("church", "Test Church 2")
        expect(self.page.locator("#id_jumuiya")).to_have_value("")
        self.picker("jumuiya").click()
        self.see(self.picker("jumuiya").get_by_role("option", name="Upendo"))
        expect(self.picker("jumuiya").get_by_role("option", name="Amani")).to_have_count(0)

    def test_completed_wizard_creates_a_pending_member(self):
        self.reach_education_step()
        self.page.get_by_role("button", name="Skip for now").click()
        self.page.locator("#id_phone_number").fill("712000001")
        self.proceed()
        self.page.locator("#id_username").fill("neema.test")
        for name in ("password", "password_confirmation"):
            self.page.locator(f"#id_{name}").fill("synthetic-Pass-2026")
        self.page.get_by_role("button", name="Submit registration").click()
        self.page.wait_for_url("**" + reverse("member_registration_complete"))
        member = Member.objects.get(user__username="neema.test")
        self.assertEqual((member.approval_status, member.jumuiya.name), ("PENDING", "Amani"))

    def test_group_choices_follow_the_church(self):
        self.reach_church_step()
        self.choose("church", "Test Church 1")
        group = self.page.get_by_role("button", name="Tehama 1")
        expect(group).to_be_hidden()
        interest = self.page.locator(".reg-field", has=self.page.locator("[name=volunteer_interest]"))
        interest.get_by_text("Yes").click()
        group.click()
        interest.get_by_role("button", name="Clear").click()
        expect(group).to_be_hidden()
        expect(self.page.locator("input[name=church_groups]")).to_be_disabled()
        interest.get_by_text("Yes").click()
        chosen = self.page.locator("input[name=church_groups]")
        expect(chosen).to_have_count(1)
        self.choose("church", "Test Church 2")
        expect(chosen).to_have_count(0)
        self.see(self.page.get_by_role("button", name="Tehama 2"))
        if folder := os.getenv("SCREENSHOT_DIR"):
            self.page.wait_for_function("document.getAnimations().every(item => item.playState !== 'running')")
            self.page.screenshot(path=f"{folder}/registration.png", full_page=True)

    def test_dates_are_checked_while_they_are_entered(self):
        self.page.locator("#id_date_of_birth").fill("01/01/2000")
        self.reach_church_step()
        self.choose("church", "Test Church 1")
        baptized = self.page.locator(".reg-field", has=self.page.locator("[name=is_baptized]"))
        baptized.get_by_text("Yes").click()
        baptism = self.page.locator("#id_baptism_date")
        problem = self.page.locator(".reg-field", has=baptism).locator(".date-field-problem")
        baptism.fill("31/12/1999")
        expect(problem).to_have_text("The date cannot be before the date of birth.")
        if folder := os.getenv("SCREENSHOT_DIR"):
            self.page.wait_for_function("document.getAnimations().every(item => item.playState !== 'running')")
            self.page.screenshot(path=f"{folder}/registration-date.png", full_page=True)
        self.proceed()
        self.see_step("Church information")
        self.page.get_by_role("button", name="Back").click()
        self.page.locator("#id_date_of_birth").fill("01/01/1990")
        self.proceed()
        self.see_step("Church information")
        expect(problem).to_have_text("")
        self.proceed()
        self.see_step(EDUCATION)
