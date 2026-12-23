from unittest.mock import patch

from django.core import mail
from django.core.cache import caches
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from redis.exceptions import ConnectionError

from churches.models import Church
from members.models import Member
from users.models import User
from users.rate_limits import request_address, throttle_response


@override_settings(AUTH_THROTTLE_ENABLED=True, AUTH_TRUSTED_PROXY_NETWORKS=[])
class PublicAccountRateLimitTests(TestCase):
    def setUp(self):
        caches["auth_limits"].clear()
        self.addCleanup(caches["auth_limits"].clear)
        self.factory = RequestFactory()
        clock = patch("users.rate_limits.time.time", return_value=1801)
        clock.start()
        self.addCleanup(clock.stop)

    def test_login_limit_applies_across_clients_and_normalizes_username(self):
        url = reverse("web_session_login")
        for i in range(8):
            result = self.client.post(url, {"username": " Sample ", "password": "incorrect"},
                                      content_type="application/json", REMOTE_ADDR=f"192.0.2.{i + 1}")
            self.assertEqual(result.status_code, 401)
        blocked = self.client.post(url, {"username": "sample", "password": "incorrect"},
                                   content_type="application/json", REMOTE_ADDR="192.0.2.99")
        self.assertEqual(blocked.status_code, 429)
        self.assertEqual(blocked["Retry-After"], "59")
        self.assertIn("no-store", blocked["Cache-Control"])
        with patch("users.rate_limits.time.time", return_value=1860):
            self.assertEqual(self.client.post(url, {"username": "sample", "password": "incorrect"},
                                              content_type="application/json").status_code, 401)

    def test_login_limit_applies_to_pending_members(self):
        church = Church.objects.create(church_code="LIMIT-001", church_name="Limit Church")
        user = User.objects.create_user(username="pending-limit", full_name="Pending Limit", password="long-password",
                                        phone_number="255712099001", role="MEMBER", church=church, is_active=False)
        Member.objects.create(user=user, church=church, bahasha_number="REG-LIMIT", is_active=False)
        payload = {"username": "pending-limit", "password": "long-password"}
        url = reverse("web_session_login")
        for _ in range(8):
            self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 403)
        self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 429)

    def test_recovery_limit_does_not_send_extra_mail(self):
        User.objects.create_user(username="recovery-limit", full_name="Recovery Limit", password="long-password",
                                 phone_number="255712099000", email="recovery@example.com", role="MEMBER")
        url = reverse("web-api-v1:account_recovery_request")
        for i in range(4):
            self.assertEqual(self.client.post(url, {"email": "recovery@example.com"}, content_type="application/json",
                                              REMOTE_ADDR=f"192.0.2.{i + 1}").status_code, 200)
        self.assertEqual(self.client.post(url, {"email": "RECOVERY@example.com"}, content_type="application/json",
                                          REMOTE_ADDR="192.0.2.99").status_code, 429)
        self.assertEqual(len(mail.outbox), 4)

    def test_untrusted_headers_do_not_change_the_rate_limit_bucket(self):
        for i in range(12):
            request = self.factory.post("/", REMOTE_ADDR="192.0.2.1", HTTP_X_REAL_IP=f"198.51.100.{i + 1}")
            self.assertIsNone(throttle_response(request, "registration"))
        self.assertEqual(throttle_response(request, "registration").status_code, 429)

    @override_settings(AUTH_TRUSTED_PROXY_NETWORKS=["192.0.2.20/32"])
    def test_trusted_proxy_must_supply_one_valid_address(self):
        for header, expected in (("198.51.100.10", "198.51.100.10"),
                                 ("198.51.100.10, 192.0.2.20", "192.0.2.20")):
            request = self.factory.post("/", REMOTE_ADDR="192.0.2.20", HTTP_X_REAL_IP=header)
            self.assertEqual(request_address(request), expected)

    def test_unavailable_cache_returns_503_without_authenticating(self):
        with patch("users.rate_limits.count_attempt", side_effect=ConnectionError), patch("users.views.authenticate") as auth:
            response = self.client.post(reverse("web_session_login"), {"username": "sample", "password": "incorrect"},
                                        content_type="application/json")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Retry-After"], "30")
        auth.assert_not_called()

    def test_ipv6_privacy_addresses_share_the_same_client_budget(self):
        first = self.factory.post("/", REMOTE_ADDR="2001:db8::1")
        second = self.factory.post("/", REMOTE_ADDR="2001:db8::2")
        self.assertEqual(request_address(first), request_address(second))

    def test_staff_swagger_and_schema_disabled_with_debug_off(self):
        for path in ("/web-api/v1/docs", "/web-api/v1/openapi.json"):
            self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get("/api/v1/openapi.json").status_code, 200)
