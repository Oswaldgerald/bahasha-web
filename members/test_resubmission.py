"""Test sign-in names and registering again after a rejection."""

import re
from datetime import timedelta

from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from audit_logs.models import AuditLog
from categories.models import ContributionCategory
from annual_targets.models import MemberAnnualTarget
from churches.models import Church
from financial_years.models import FinancialYear
from members.models import Member
from members.resubmission import GRANT_KEY
from members.services import approve_member, reject_member
from users.models import User

PASSWORD = "Synthetic-Pass-2026"


@override_settings(APPLICATION_EMAIL_VERIFICATION=True, EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class ResubmissionTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="RES-1", church_name="Resubmission Church")
        self.admin = User.objects.create_user(
            username="res-admin", full_name="Admin", phone_number="+255700300001", role="ADMIN", church=self.church,
        )
        self.user = User.objects.create_user(
            username="Rehema", full_name="Rehema First", phone_number="+255700300002", password=PASSWORD,
            role="MEMBER", church=self.church, is_active=False, email="old@example.com",
        )
        self.member = Member.objects.create(
            user=self.user, church=self.church, bahasha_number="41", occupation="Farmer",
            approval_status="PENDING", is_active=False, demographics="Staff note",
        )

    def register(self, **changes):
        return self.client.post(reverse("web_member_registration_create"), {
            "full_name": "Rehema Second", "phone_country_code": "255", "phone_number": "0700300002",
            "username": "rehema.new", "password": "Another-Pass-2026", "password_confirmation": "Another-Pass-2026",
            **changes,
        })

    def login(self, username, password=PASSWORD):
        return self.client.post(reverse("web_session_login"), {"username": username, "password": password},
                                content_type="application/json")

    def request_code(self):
        data = {"phone_country_code": "255", "phone_number": "0700300002", "purpose": "resubmission", "channel": "email"}
        response = self.client.post(reverse("member_application_email_code"), data | {"email": "other@example.com"})
        self.assertEqual(response.status_code, 202)
        self.assertEqual(mail.outbox[-1].to, ["old@example.com"])
        return data | {"code": re.search(r"\b[0-9]{12}\b", mail.outbox[-1].body).group()}

    def verify(self, payload):
        return self.client.post(reverse("member_application_verify"), payload)

    def test_rejected_person_returns_to_the_queue_with_the_rejection_visible(self):
        reject_member(self.member)
        response = self.register()
        self.assertEqual(response.status_code, 409)
        self.assertTrue(response.json()["resubmissionVerificationRequired"])
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(PASSWORD))
        payload = self.request_code()
        self.assertEqual(self.verify(payload | {"code": "bad"}).status_code, 400)
        self.assertEqual(self.verify(payload).json(), {"verified": True})
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.verify(payload).status_code, 400)
        self.assertEqual(self.register().status_code, 201)
        self.assertNotIn(GRANT_KEY, self.client.session)
        self.assertEqual(Member.objects.count(), 1)
        member = Member.objects.select_related("user").get()
        self.assertEqual((member.approval_status, member.bahasha_number, member.is_active, member.user.is_active),
                         ("PENDING", "41", False, False))
        self.assertEqual((member.user.full_name, member.user.username, member.user.email, member.occupation),
                         ("Rehema Second", "rehema.new", "", ""))
        self.assertEqual(member.demographics, "Staff note")
        self.assertTrue(member.user.check_password("Another-Pass-2026"))
        self.assertTrue(AuditLog.objects.filter(description__contains="after an earlier rejection").exists())
        self.client.force_login(self.admin)
        row = self.client.get(reverse("web-api-v1:member_approval_queue")).json()["items"][0]
        self.assertIsNotNone(row["last_rejected_at"])
        approve_member(member)
        self.client.logout()
        self.assertEqual(self.login("rehema.new", "Another-Pass-2026").status_code, 200)

    def test_rejected_person_can_keep_their_username(self):
        reject_member(self.member)
        self.assertEqual(self.verify(self.request_code()).status_code, 200)
        self.assertEqual(self.register(username="rehema").status_code, 201)

    def test_verification_cannot_be_reused_in_another_browser_or_after_expiry(self):
        reject_member(self.member)
        self.assertEqual(self.verify(self.request_code()).status_code, 200)
        verified_client, self.client = self.client, Client()
        self.assertEqual(self.register().status_code, 409)
        self.client = verified_client
        session = self.client.session
        session[GRANT_KEY] = session[GRANT_KEY] | {"verified_at": (timezone.now() - timedelta(minutes=21)).timestamp()}
        session.save()
        self.assertEqual(self.register().status_code, 409)

    def test_grant_does_not_apply_to_a_later_rejection(self):
        reject_member(self.member)
        self.assertEqual(self.verify(self.request_code()).status_code, 200)
        reject_member(self.member)
        self.assertEqual(self.register().status_code, 409)

    @override_settings(APPLICATION_EMAIL_VERIFICATION=False)
    def test_resubmission_fails_closed_without_email_verification(self):
        reject_member(self.member)
        response = self.register()
        self.assertEqual(response.status_code, 409)
        self.assertFalse(response.json()["resubmissionVerificationRequired"])

    def test_pending_and_approved_people_cannot_be_replaced(self):
        self.assertIn("phone_number", self.register().json()["errors"])
        approve_member(self.member)
        self.assertIn("phone_number", self.register().json()["errors"])

    def test_staff_accounts_and_records_with_finances_are_not_replaced(self):
        reject_member(self.member)
        year = FinancialYear.objects.create(church=self.church, year=2026, start_date="2026-01-01", end_date="2026-12-31")
        target = MemberAnnualTarget.objects.create(
            church=self.church, member=self.member, financial_year=year, target_amount=100,
            category=ContributionCategory.objects.create(church=self.church, name="Sadaka"),
        )
        self.assertIn("phone_number", self.register().json()["errors"])
        target.delete()
        User.objects.filter(pk=self.user.pk).update(additional_roles=["AUDITOR"])
        self.assertIn("phone_number", self.register().json()["errors"])

    def test_another_persons_username_stays_taken(self):
        reject_member(self.member)
        errors = self.register(username="RES-admin").json()["errors"]
        self.assertEqual(list(errors), ["username"])

    def test_notices_need_the_correct_password_and_ignore_capitals(self):
        self.assertIn("waiting for approval", self.login("rehema").json()["error"])
        reject_member(self.member)
        self.assertIn("not approved", self.login("REHEMA").json()["error"])
        self.assertEqual(self.login("rehema", "wrong").json()["error"], "Invalid username or password.")

    def test_sign_in_ignores_capitals_but_separates_older_lookalikes(self):
        approve_member(self.member)
        self.assertEqual(self.login("rehema").status_code, 200)
        self.client.logout()
        User.objects.create_user(username="rehema", full_name="Lookalike", phone_number="+255700300003",
                                 password="Lookalike-Pass-2026", role="MEMBER", church=self.church)
        self.assertEqual(self.login("rehema").status_code, 401)
        self.assertEqual(self.login("Rehema").status_code, 200)
