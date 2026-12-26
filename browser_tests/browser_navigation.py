"""Smoke-test moving between staff screens from the sidebar."""

import os

from django.urls import reverse
from playwright.sync_api import expect

from .base import BrowserTestCase, create_church, create_staff

IS_ON_TOP = """link => {
    const box = link.getBoundingClientRect();
    return link.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2));
}"""


class SidebarNavigationTests(BrowserTestCase):
    def setUp(self):
        super().setUp()
        self.page.set_default_timeout(8000)
        self.sign_in(create_staff(create_church(1), "ADMIN", "255700000301"))
        self.held = []

    def snap(self, name):
        """Save a screenshot when SCREENSHOT_DIR is set."""
        if folder := os.getenv("SCREENSHOT_DIR"):
            self.page.screenshot(path=f"{folder}/{name}.png")

    def sidebar_link(self, name):
        return self.page.get_by_label("Main navigation").get_by_role("link", name=name, exact=True)

    def open_dashboard(self):
        self.open(reverse("web_dashboard"))
        self.see(self.page.get_by_role("heading", name="Workspace overview"))
        self.page.evaluate("window.sameDocument = true")

    def see_loaded(self, route, name):
        self.page.wait_for_url("**" + reverse(route))
        expect(self.sidebar_link(name)).to_have_attribute("aria-current", "page")
        expect(self.page.locator(".staff-bootstrap")).to_have_count(0)

    def test_sidebar_stays_visible_while_a_screen_loads(self):
        self.open_dashboard()
        self.page.route("**/web-api/v1/members/**", self.held.append)
        self.sidebar_link("Members").click()
        self.see(self.page.get_by_text("Loading washarika"))
        self.snap("loading-members")
        for name in ("Dashboard", "Members"):
            self.assertTrue(self.sidebar_link(name).evaluate(IS_ON_TOP), name)
        for route in self.held:
            route.continue_()
        self.see_loaded("web_members", "Members")
        self.assertTrue(self.page.evaluate("window.sameDocument"))

    def test_back_forward_and_refresh_keep_the_right_screen(self):
        self.open_dashboard()
        self.sidebar_link("Members").click()
        self.see_loaded("web_members", "Members")
        self.sidebar_link("Jumuiya").click()
        self.see_loaded("web_jumuiya", "Jumuiya")
        self.page.go_back()
        self.see_loaded("web_members", "Members")
        self.page.go_forward()
        self.see_loaded("web_jumuiya", "Jumuiya")
        self.assertTrue(self.page.evaluate("window.sameDocument"))
        self.page.reload()
        self.see_loaded("web_jumuiya", "Jumuiya")
