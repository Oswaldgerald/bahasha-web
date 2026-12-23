"""Smoke-test the public registration wizard."""

import os

from django.urls import reverse
from playwright.sync_api import expect

from churches.models import ChurchGroup
from jumuiya.models import Jumuiya
from members.models import Member

from .base import BrowserTestCase, create_church

EDUCATION = "Education & work"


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
