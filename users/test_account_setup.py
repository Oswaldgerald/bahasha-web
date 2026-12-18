import re
from smtplib import SMTPException
from unittest.mock import patch
from urllib.parse import urlsplit

from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from audit_logs.models import AuditLog
from churches.models import Church
from members.csv_io import import_members_csv
from members.models import Member
from users.models import User


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class AccountSetupTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="SETUP", church_name="Setup Church")
        self.admin = User.objects.create_user(username="setup-admin", full_name="Setup Admin",
                                              phone_number="255712000101", role="ADMIN", church=self.church)
        import_members_csv(SimpleUploadedFile("members.csv", (
            b"full_name,phone_number,bahasha_number,email\n"
            b"Imported Member,0712000102,SETUP-001,imported@example.com\n"
        )), self.admin)
        self.member = Member.objects.get(bahasha_number="SETUP-001")
        self.account = self.member.user
        self.action = reverse("web-api-v1:account_action", args=[self.account.pk])
        self.client.force_login(self.admin)

    def invite(self):
        return self.client.post(self.action, {"action": "setup"}, content_type="application/json")

    def email_path(self):
        return urlsplit(re.search(r"https?://\S+/account-setup/\S+", mail.outbox[-1].body).group()).path

    def test_imported_member_can_set_password_once_and_sign_in(self):
        self.assertFalse(self.account.has_usable_password())
        other = User.objects.create_user(username="same-email", email=self.account.email, role="MEMBER",
                                         phone_number="255712000104", church=self.church)
        listing = reverse("web-api-v1:account_directory")
        row = self.client.get(listing, {"q": self.account.username}).json()["items"][0]
        self.assertTrue(row["setup_available"])
        self.assertFalse(row["reset_available"])
        self.assertEqual(self.invite().status_code, 200)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.account.email])
        self.assertIn(self.account.username, mail.outbox[0].body)
        self.assertNotIn(other.username, mail.outbox[0].body)
        self.assertTrue(AuditLog.objects.filter(entity_type="User", entity_id=str(self.account.pk),
                                               description__contains="first-password setup").exists())

        browser = Client(enforce_csrf_checks=True)
        email_path = self.email_path()
        uid, token = email_path.strip("/").split("/")[-2:]
        self.assertContains(browser.get(reverse("password_reset_confirm", args=[uid, token])), 'data-mode="invalid"')
        response = browser.get(email_path)
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(token, response["Location"])
        self.assertContains(browser.get(response["Location"]), 'data-mode="setup"')
        endpoint = reverse("web-api-v1:account_setup_submit", args=[uid])
        password = "First-Password-947!Example"
        form = {"new_password1": password, "new_password2": password}
        self.assertEqual(Client().post(endpoint, form).status_code, 409)
        self.assertEqual(browser.post(endpoint, form).status_code, 403)
        headers = {"X-CSRFToken": browser.cookies["csrftoken"].value}
        self.assertEqual(browser.post(endpoint, {**form, "new_password2": "different"}, headers=headers).status_code, 422)
        saved = browser.post(endpoint, form, headers=headers)
        self.assertEqual(saved.json()["redirect"], reverse("account_setup_complete"))
        self.assertNotIn("_auth_user_id", browser.session)
        self.assertEqual(browser.post(endpoint, form, headers=headers).status_code, 409)
        self.assertContains(browser.get(email_path), 'data-mode="setup-invalid"')
        self.assertEqual(self.invite().status_code, 409)
        self.assertTrue(browser.login(username=self.account.username, password=password))
        other.refresh_from_db()
        self.assertFalse(other.has_usable_password())

    def test_invitation_respects_church_scope_and_rechecks_approval(self):
        self.assertEqual(self.invite().status_code, 200)
        path = self.email_path()
        self.member.approval_status = "PENDING"
        self.member.save(update_fields=["approval_status"])
        self.assertEqual(self.invite().status_code, 409)
        self.assertContains(Client().get(path), 'data-mode="setup-invalid"')
        other = Church.objects.create(church_code="OUTSIDE", church_name="Outside")
        self.admin.church = other
        self.admin.save(update_fields=["church"])
        self.assertEqual(self.invite().status_code, 404)
        self.assertEqual(len(mail.outbox), 1)

    def test_missing_email_and_delivery_failure_do_not_set_password(self):
        self.account.email = ""
        self.account.save(update_fields=["email"])
        self.assertEqual(self.invite().status_code, 409)
        self.account.email = "imported@example.com"
        self.account.save(update_fields=["email"])
        with patch("users.web_api.send_account_setup", side_effect=SMTPException):
            self.assertEqual(self.invite().status_code, 503)
        self.assertFalse(AuditLog.objects.filter(description__contains="first-password setup").exists())
        self.account.refresh_from_db()
        self.assertFalse(self.account.has_usable_password())
