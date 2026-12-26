import re
from datetime import timedelta
from unittest.mock import patch

from django.core import mail
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from churches.models import Church
from members.models import ApplicationAccessCode, Member
from users.models import User


@override_settings(
    APPLICATION_EMAIL_VERIFICATION=True,
    EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
)
class ApplicationEmailTests(TestCase):
    def setUp(self):
        church = Church.objects.create(church_code="MAIL01", church_name="Test Church")
        self.user = User.objects.create_user(
            username="applicant", full_name="Test Applicant", phone_number="+255700100022",
            email="applicant@example.com", church=church, is_active=False,
        )
        self.member = Member.objects.create(
            user=self.user, church=church, bahasha_number="100", approval_status="PENDING", is_active=False,
        )
        self.send = reverse("member_application_email_code")
        self.verify = reverse("member_application_verify")
        self.update = reverse("member_application_update")
        self.phone = {"phone_number": "0700 100 022"}

    def request_code(self, **extra):
        response = self.client.post(self.send, self.phone | extra)
        self.assertEqual(response.status_code, 202)
        return response

    def email_payload(self):
        code = re.search(r"\b[0-9]{12}\b", mail.outbox[-1].body).group()
        return self.phone | {"code": code, "channel": "email"}

    def test_email_verification_is_single_use_and_does_not_approve_membership(self):
        response = self.request_code(email="attacker@example.com")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(mail.outbox[0].to, [self.user.email])
        self.assertNotIn(self.user.email, response.content.decode())
        payload = self.email_payload()
        self.assertNotIn(payload["code"], response.content.decode())
        self.assertNotEqual(ApplicationAccessCode.objects.get(member=self.member).digest, payload["code"])
        self.assertEqual(self.client.post(self.verify, payload | {"channel": "office"}).status_code, 400)
        verified = self.client.post(self.verify, payload).json()
        self.assertEqual(verified["approval"], "Pending")
        self.assertEqual(self.client.post(self.verify, payload).status_code, 400)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.post(self.update, {
            "full_name": "Corrected Name", "residence_street": "Shekilango",
            "residence_house_number": "12B", "edit_token": verified["editToken"],
        }).status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual((self.member.residence_street, self.member.residence_house_number), ("Shekilango", "12B"))
        self.assertEqual(self.member.approval_status, "PENDING")
        self.assertFalse(self.member.user.is_active)

    def test_accepted_response_does_not_disclose_who_received_email(self):
        sent = self.request_code().json()
        self.assertEqual(self.request_code(phone_number="0700100023").json(), sent)
        self.user.email = ""
        self.user.save(update_fields=["email"])
        self.assertEqual(self.request_code().json(), sent)
        self.assertEqual(len(mail.outbox), 1)

    def test_bahasha_search_requires_email_code_and_only_shows_verified_record(self):
        self.member.bahasha_number = "B3124"
        self.member.approval_status = "APPROVED"
        self.member.is_active = True
        self.member.save(update_fields=["bahasha_number", "approval_status", "is_active"])
        self.user.is_active = True
        self.user.save(update_fields=["is_active"])
        lookup = {"bahasha_number": "b3124"}
        response = self.client.post(self.send, lookup)
        self.assertEqual(response.status_code, 202)
        self.assertNotIn("approval", response.json())
        payload = lookup | {"code": self.email_payload()["code"], "channel": "email"}
        self.assertEqual(self.client.post(self.verify, payload | {"bahasha_number": "B3125"}).status_code, 400)
        verified = self.client.post(self.verify, payload)
        self.assertEqual(verified.status_code, 200)
        result = verified.json()
        self.assertEqual((result["number"], result["approval"], result["active"]), ("B3124", "Approved", True))
        self.assertNotIn("full_name", result["fields"])
        self.assertEqual(self.client.post(self.update, {"full_name": "Changed"}).status_code, 403)
        self.assertEqual(self.client.post(self.update, {
            "edit_token": result["editToken"], "occupation": "Teacher", "full_name": "Changed",
        }).status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual(self.member.occupation, "Teacher")
        self.assertEqual(self.member.user.full_name, "Test Applicant")

    def test_cannot_submit_two_identifiers(self):
        self.assertEqual(self.client.post(self.send, self.phone | {"bahasha_number": "100"}).status_code, 400)

    def test_email_cooldown_and_expiry_leave_office_code_in_place(self):
        office = ApplicationAccessCode.objects.create(
            member=self.member, digest="office-digest", expires_at=timezone.now() + timedelta(minutes=15),
        )
        self.request_code()
        self.request_code()
        self.assertEqual(len(mail.outbox), 1)
        ApplicationAccessCode.objects.filter(member=self.member, channel="email").update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )
        self.assertEqual(self.client.post(self.verify, self.email_payload()).status_code, 400)
        self.request_code()
        self.assertEqual(len(mail.outbox), 2)
        office.refresh_from_db()
        self.assertEqual(office.digest, "office-digest")

    def end_resend_wait(self):
        """Age the current code past the resend wait."""
        ApplicationAccessCode.objects.filter(member=self.member, channel="email").update(
            expires_at=timezone.now() + timedelta(minutes=13, seconds=59),
        )

    def test_new_code_after_verification_waits_a_minute_and_keeps_the_edit_session(self):
        self.assertEqual(self.request_code().json()["retryAfter"], 60)
        verified = self.client.post(self.verify, self.email_payload()).json()
        self.request_code()
        self.assertEqual(len(mail.outbox), 1)
        self.end_resend_wait()
        Client().post(self.send, self.phone)
        self.assertEqual(len(mail.outbox), 2)
        update = {"full_name": "Corrected Name", "edit_token": verified["editToken"]}
        self.assertEqual(self.client.post(self.update, update).status_code, 200)
        self.assertEqual(self.client.post(self.verify, self.email_payload()).status_code, 200)

    def test_edit_session_expires_after_twenty_minutes(self):
        self.request_code()
        verified = self.client.post(self.verify, self.email_payload()).json()
        session = self.client.session
        grant = session["pending_application_access"]
        session["pending_application_access"] = grant | {"verified_at": grant["verified_at"] - 20 * 60}
        session.save()
        self.assertEqual(self.client.post(self.update, {
            "full_name": "Corrected Name", "edit_token": verified["editToken"],
        }).status_code, 403)

    def test_exhausted_code_can_be_replaced_after_a_minute(self):
        self.request_code()
        payload = self.email_payload()
        wrong = "1" * 12 if payload["code"] == "0" * 12 else "0" * 12
        for _ in range(5):
            self.client.post(self.verify, payload | {"code": wrong})
        self.assertEqual(self.client.post(self.verify, payload).status_code, 400)
        self.end_resend_wait()
        self.request_code()
        self.assertEqual(len(mail.outbox), 2)
        self.assertEqual(self.client.post(self.verify, self.email_payload()).status_code, 200)

    def test_email_change_invalidates_code_and_grant(self):
        self.request_code()
        payload = self.email_payload()
        self.user.email = "new@example.com"
        self.user.save(update_fields=["email"])
        self.assertEqual(self.client.post(self.verify, payload).status_code, 400)
        ApplicationAccessCode.objects.filter(member=self.member, channel="email").delete()
        self.request_code()
        verified = self.client.post(self.verify, self.email_payload())
        self.assertEqual(verified.status_code, 200)
        self.user.email = "changed@example.com"
        self.user.save(update_fields=["email"])
        self.assertEqual(self.client.post(self.update, {
            "full_name": "Corrected Name", "edit_token": verified.json()["editToken"],
        }).status_code, 403)

    def test_failed_delivery_returns_generic_response_and_discards_code(self):
        with patch("members.application_access.send_mail", side_effect=OSError), self.assertLogs(
            "members.application_access", level="WARNING",
        ):
            response = self.request_code()
        self.assertEqual(response.json(), self.request_code(phone_number="0700100023").json())
        self.assertFalse(ApplicationAccessCode.objects.filter(member=self.member).exists())

    def test_csrf_and_feature_flag(self):
        self.assertEqual(Client(enforce_csrf_checks=True).post(self.send, self.phone).status_code, 403)
        with self.settings(APPLICATION_EMAIL_VERIFICATION=False):
            self.assertEqual(self.client.post(self.send, self.phone).status_code, 404)
