"""Test mobile sign-in limits and the explanations given to unapproved members."""

import uuid
from unittest.mock import patch

from django.core import mail
from django.core.cache import caches
from django.test import TestCase, override_settings
from django.urls import reverse
from redis.exceptions import ConnectionError

from churches.models import Church
from members.models import Member
from users.models import User
from users.sign_in import MEMBERSHIP_NOTICES

PASSWORD = "Synthetic-Pass-2026"
TOKEN = "/api/v1/auth/token"
REFRESH = "/api/v1/auth/token/refresh"
FORGOT = "/api/v1/auth/password/forgot"


class MobileSignInTestCase(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="SIGN-1", church_name="Sign In Church")
        self.user = User.objects.create_user(
            username="sign-member", password=PASSWORD, full_name="Amina Mushi", email="sign@example.test",
            phone_number="+255700400001", role="MEMBER", church=self.church,
        )
        self.member = Member.objects.create(
            user=self.user, church=self.church, bahasha_number="SIGN-1", approval_status="APPROVED",
        )

    def post(self, path, payload, address="192.0.2.1"):
        return self.client.post(path, payload, content_type="application/json", REMOTE_ADDR=address)

    def sign_in(self, identifier="sign-member", password=PASSWORD, address="192.0.2.1"):
        return self.post(TOKEN, {
            "identifier": identifier, "password": password,
            "device": {"installation_id": str(uuid.uuid4()), "platform": "android"},
        }, address)


class MobileMembershipNoticeTests(MobileSignInTestCase):
    def set_status(self, status, *, account_active):
        Member.objects.filter(pk=self.member.pk).update(approval_status=status)
        User.objects.filter(pk=self.user.pk).update(is_active=account_active)

    def test_correct_password_explains_an_unapproved_membership(self):
        for status, notice in MEMBERSHIP_NOTICES.items():
            for account_active in (False, True):
                with self.subTest(status=status, account_active=account_active):
                    self.set_status(status, account_active=account_active)
                    response = self.sign_in("0700400001")
                    self.assertEqual(response.status_code, 403, response.content)
                    self.assertEqual(response.json()["error"]["code"], "MEMBER_NOT_APPROVED")
                    self.assertEqual(response.json()["error"]["message"], notice)

    def test_wrong_password_does_not_reveal_the_status(self):
        self.set_status("PENDING", account_active=False)
        response = self.sign_in(password="wrong")
        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json()["error"]["code"], "AUTHENTICATION_FAILED")


@override_settings(AUTH_THROTTLE_ENABLED=True, AUTH_TRUSTED_PROXY_NETWORKS=[])
class MobileSignInLimitTests(MobileSignInTestCase):
    def setUp(self):
        super().setUp()
        caches["auth_limits"].clear()
        self.addCleanup(caches["auth_limits"].clear)
        clock = patch("users.rate_limits.time.time", return_value=1801)
        clock.start()
        self.addCleanup(clock.stop)

    def assert_limited(self, response):
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response.json()["error"]["code"], "RATE_LIMITED")

    def test_username_phone_and_website_share_one_account_limit(self):
        names = ["sign-member", "SIGN-MEMBER", "0700400001", "+255700400001", " sign-member ", "+255 700 400 001"]
        for i, name in enumerate(names):
            self.assertEqual(self.sign_in(name, "wrong", f"192.0.2.{i + 1}").status_code, 401)
        for i in range(2):
            web = self.post(reverse("web_session_login"), {"username": "sign-member", "password": "wrong"},
                            f"198.51.100.{i + 1}")
            self.assertEqual(web.status_code, 401)
        self.assert_limited(self.sign_in(address="192.0.2.99"))

    def test_one_address_cannot_try_many_accounts(self):
        for i in range(30):
            self.assertEqual(self.sign_in(f"unknown-{i}").status_code, 401)
        self.assert_limited(self.sign_in("unknown-30"))

    def test_password_reset_limit_does_not_send_extra_mail(self):
        for i in range(4):
            self.assertEqual(self.post(FORGOT, {"email": "sign@example.test"}, f"192.0.2.{i + 1}").status_code, 202)
        self.assert_limited(self.post(FORGOT, {"email": "SIGN@example.test"}, "192.0.2.99"))
        self.assertEqual(len(mail.outbox), 4)

    def test_renewal_is_limited(self):
        for _ in range(10):
            self.assertEqual(self.post(REFRESH, {"refresh_token": "guess"}).status_code, 401)
        self.assert_limited(self.post(REFRESH, {"refresh_token": "guess"}))

    def test_unavailable_limiter_refuses_without_checking_the_password(self):
        with patch("users.rate_limits.count_attempt", side_effect=ConnectionError), \
                patch("users.api.router.authenticate") as authenticate:
            response = self.sign_in()
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["error"]["code"], "SERVICE_UNAVAILABLE")
        authenticate.assert_not_called()
