"""Smoke-test how the sign-in button behaves while a request is running."""

import re

from django.urls import reverse
from playwright.sync_api import expect

from users.models import User

from .base import BrowserTestCase

PASSWORD = "strong-test-password"
SUBMIT_BUTTON = ".auth-submit"


class LoginButtonTests(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            username="browser-login", password=PASSWORD, full_name="Browser Login",
            phone_number="255700000201", role="ADMIN",
        )
        self.open(reverse("login"))
        self.button = self.page.locator(SUBMIT_BUTTON)

    def submit(self, password):
        self.page.get_by_label("Username").fill(self.user.username)
        self.page.locator("#id_password").fill(password)
        self.button.click()

    def sign_in_without_leaving(self):
        """Sign in while the dashboard answers "no content", so this page stays open."""
        dashboard = f"**{reverse('web_dashboard')}"
        self.page.route(dashboard, lambda route: route.fulfill(status=204))
        with self.page.expect_response(dashboard):
            self.submit(PASSWORD)

    def test_sign_in_opens_the_dashboard(self):
        self.submit(PASSWORD)

        expect(self.page).to_have_url(re.compile(f"{reverse('web_dashboard')}$"))

    def test_button_stays_busy_until_the_next_page_opens(self):
        self.sign_in_without_leaving()

        expect(self.button).to_be_disabled()
        expect(self.button).to_have_text("Signing in...")

    def test_button_is_ready_again_after_a_wrong_password(self):
        self.submit("wrong-password")

        expect(self.page.get_by_role("alert")).to_have_text("Invalid username or password.")
        expect(self.button).to_be_enabled()
        expect(self.button).to_have_text("Sign in")

    def test_button_is_ready_again_when_the_browser_restores_the_page(self):
        self.sign_in_without_leaving()
        expect(self.button).to_be_disabled()

        self.page.evaluate("dispatchEvent(new PageTransitionEvent('pageshow', {persisted: true}))")

        expect(self.button).to_be_enabled()
