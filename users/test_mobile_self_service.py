"""Test members' own detail and password changes through the mobile API."""

import json
import uuid

from django.test import TestCase, override_settings

from audit_logs.models import AuditLog
from churches.models import Church
from members.models import Member
from users.models import ApiTokenSession, User

PASSWORD = "Synthetic-Pass-2026"
NEW_PASSWORD = "Replacement-Pass-2027"
DETAILS = "/api/v1/me/details"
CHANGE = "/api/v1/auth/password/change"


class MobileSelfServiceTestCase(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="SELF-1", church_name="Self Service Church")
        self.user = User.objects.create_user(
            username="self-member", password=PASSWORD, full_name="Amina Mushi",
            phone_number="+255700300001", role="MEMBER", church=self.church,
        )
        self.member = Member.objects.create(
            user=self.user, church=self.church, bahasha_number="SELF-1",
            approval_status="APPROVED", occupation="Teacher",
        )
        self.tokens = self.sign_in().json()

    def sign_in(self, password=PASSWORD):
        return self.client.post("/api/v1/auth/token", {
            "identifier": "self-member", "password": password,
            "device": {"installation_id": str(uuid.uuid4()), "platform": "android"},
        }, content_type="application/json")

    def call(self, method, path, payload=None, token=None):
        return getattr(self.client, method)(
            path, data=None if payload is None else json.dumps(payload), content_type="application/json",
            headers={"Authorization": f"Bearer {token or self.tokens['access_token']}"},
        )


class MobileDetailsTests(MobileSelfServiceTestCase):
    def test_member_reads_and_updates_only_permitted_details(self):
        self.assertEqual(self.call("get", DETAILS).json()["occupation"], "Teacher")
        response = self.call("patch", DETAILS, {
            "education": "Diploma", "bahasha_number": "CLAIMED", "approval_status": "REJECTED",
        })
        self.assertEqual(response.status_code, 200, response.content)
        self.member.refresh_from_db()
        self.assertEqual((self.member.education, self.member.occupation), ("Diploma", "Teacher"))
        self.assertEqual((self.member.bahasha_number, self.member.approval_status), ("SELF-1", "APPROVED"))
        self.assertTrue(AuditLog.objects.filter(user=self.user, action="PROFILE_UPDATED").exists())

    def test_details_can_be_cleared(self):
        for empty in ("", None):
            with self.subTest(empty=empty):
                Member.objects.filter(pk=self.member.pk).update(occupation="Teacher")
                self.assertEqual(self.call("patch", DETAILS, {"occupation": empty}).json()["occupation"], "")

    def test_overlong_details_are_reported_by_field(self):
        response = self.call("patch", DETAILS, {"residence_house_number": "x" * 41})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(list(response.json()["error"]["fields"]), ["residence_house_number"])

    def test_details_require_a_mobile_session(self):
        self.assertEqual(self.client.get(DETAILS).status_code, 401)


class MobilePasswordTests(MobileSelfServiceTestCase):
    def change(self, current=PASSWORD, new=NEW_PASSWORD):
        return self.call("post", CHANGE, {"current_password": current, "new_password": new})

    def test_change_ends_other_sessions_and_keeps_this_device_signed_in(self):
        other = self.sign_in().json()
        response = self.change()
        self.assertEqual(response.status_code, 200, response.content)
        for old in (self.tokens, other):
            self.assertEqual(self.call("get", DETAILS, token=old["access_token"]).status_code, 401)
        self.assertEqual(self.call("get", DETAILS, token=response.json()["access_token"]).status_code, 200)
        self.assertEqual(ApiTokenSession.objects.filter(user=self.user, revoked_at=None).count(), 1)
        self.assertEqual(self.sign_in().status_code, 401)
        self.assertEqual(self.sign_in(NEW_PASSWORD).status_code, 200)
        self.assertTrue(AuditLog.objects.filter(description__contains="changed their password").exists())

    def test_wrong_current_password_keeps_the_session_and_password(self):
        response = self.change(current="wrong")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(list(response.json()["error"]["fields"]), ["current_password"])
        self.assertEqual(self.call("get", DETAILS).status_code, 200)
        self.assertEqual(self.sign_in().status_code, 200)

    def test_new_password_follows_the_website_rules(self):
        response = self.change(new="123")
        self.assertEqual(response.status_code, 422)
        self.assertEqual(list(response.json()["error"]["fields"]), ["new_password"])

    @override_settings(AUTH_THROTTLE_ENABLED=True)
    def test_guessing_the_current_password_is_limited(self):
        statuses = [self.change(current="wrong").status_code for _ in range(11)]
        self.assertEqual(statuses[-1], 429)
        self.assertEqual(self.change().json()["error"]["code"], "RATE_LIMITED")
