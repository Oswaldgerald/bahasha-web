"""Shared Chromium setup for smoke tests against a live Django test server."""

import os
from datetime import date

from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from playwright.sync_api import expect, sync_playwright

from categories.models import ContributionCategory
from churches.models import Church
from contribution_weeks.models import ContributionWeek
from financial_years.models import FinancialYear
from users.models import User

# Playwright's sync API keeps an event loop running in the test thread.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

DESKTOP = {"width": 1280, "height": 900}
MOBILE = {"width": 390, "height": 844}
SKIPPED_TRANSITION = "Transition was aborted"


class BrowserTestCase(StaticLiveServerTestCase):
    """Open one isolated browser page per test and fail on script errors."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        playwright = sync_playwright().start()
        cls.addClassCleanup(playwright.stop)
        # BROWSER_CHANNEL=chrome uses an installed Chrome instead of Chromium.
        cls.browser = playwright.chromium.launch(channel=os.getenv("BROWSER_CHANNEL") or None)
        cls.addClassCleanup(cls.browser.close)

    def setUp(self):
        context = self.browser.new_context(viewport=DESKTOP)
        self.addCleanup(context.close)
        self.page = context.new_page()
        self.script_errors = []
        self.page.on("pageerror", self.record_error)

    def tearDown(self):
        self.assertEqual(self.script_errors, [])

    def record_error(self, error):
        """Keep script errors, ignoring page transitions that Chromium skips."""
        if not error.message.startswith(SKIPPED_TRANSITION):
            self.script_errors.append(error.message)

    def open(self, path):
        return self.page.goto(self.live_server_url + path)

    def sign_in(self, user):
        self.client.force_login(user)
        self.page.context.add_cookies([{
            "name": "sessionid", "value": self.client.cookies["sessionid"].value,
            "url": self.live_server_url,
        }])

    def assert_fits_viewport(self):
        overflow = "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        self.assertLessEqual(self.page.evaluate(overflow), 0)

    @staticmethod
    def see(locator):
        expect(locator).to_be_visible()


def create_church(index):
    """Create a synthetic church."""
    return Church.objects.create(church_name=f"Test Church {index}", church_code=f"BT-{index}")


def create_staff(church, role, phone_number):
    """Create a synthetic staff account."""
    return User.objects.create_user(
        username=f"browser-{role.lower()}", full_name=f"Browser {role.title()}",
        phone_number=phone_number, role=role, church=church,
    )


def create_period(church, year):
    """Create an active year with one active week and a category."""
    period = FinancialYear.objects.create(
        church=church, year=year, is_active=True,
        start_date=date(year, 1, 1), end_date=date(year, 12, 31),
    )
    week = ContributionWeek.objects.create(
        church=church, financial_year=period, week_number=1,
        sunday_date=date(year, 1, 4), is_active=True,
    )
    category = ContributionCategory.objects.create(church=church, name="Sadaka")
    return period, week, category
