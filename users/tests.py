from io import BytesIO
import re
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit

from PIL import Image
from django.contrib.auth.hashers import MD5PasswordHasher
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.test import override_settings
from django.urls import reverse

from churches.models import Church
from members.models import Member
from users.models import User
from users.tokens import active_member_for_user


class SessionAuthenticationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="admin",
            password="strong-test-password",
            full_name="System Administrator",
            phone_number="255700000001",
            role="ADMIN",
            email="admin@example.com",
        )

    def sign_in(self, payload):
        return self.client.post(reverse("web_session_login"), payload, content_type="application/json")

    def test_login_redirects_to_dashboard(self):
        response = self.sign_in(
            {"username": "admin", "password": "strong-test-password"},
        )

        self.assertEqual(response.json(), {"redirect": reverse("web_dashboard")})

    def test_invalid_login_renders_error(self):
        response = self.sign_in(
            {"username": "admin", "password": "wrong-password"},
        )

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"error": "Invalid username or password."})

    def create_applicant(self, approval_status):
        church = Church.objects.create(church_code="LOGIN-001", church_name="Login Church")
        user = User.objects.create_user(
            username="applicant", password="strong-test-password", full_name="New Applicant",
            phone_number="255700000003", role="MEMBER", church=church, is_active=False,
        )
        return Member.objects.create(
            user=user, church=church, bahasha_number="REG-LOGIN", approval_status=approval_status, is_active=False,
        )

    def test_pending_member_with_correct_password_is_told_to_seek_approval(self):
        self.create_applicant("PENDING")

        response = self.sign_in({"username": " applicant ", "password": "strong-test-password"})

        self.assertEqual(response.status_code, 403)
        self.assertIn("waiting for approval", response.json()["error"])
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_pending_member_with_wrong_password_gets_generic_error(self):
        self.create_applicant("PENDING")

        response = self.sign_in({"username": "applicant", "password": "wrong-password"})

        self.assertEqual(response.status_code, 401)
        self.assertEqual(response.json(), {"error": "Invalid username or password."})

    def test_failed_login_hashes_equally_for_pending_and_unknown_accounts(self):
        self.create_applicant("PENDING")
        counts = []
        for username in ("applicant", "nobody"):
            with patch.object(MD5PasswordHasher, "encode", autospec=True, side_effect=MD5PasswordHasher.encode) as encode:
                self.sign_in({"username": username, "password": "wrong-password"})
            counts.append(encode.call_count)

        self.assertEqual(counts[0], counts[1])

    def test_rejected_member_is_told_they_can_register_again(self):
        self.create_applicant("REJECTED")

        response = self.sign_in({"username": "applicant", "password": "strong-test-password"})

        self.assertEqual(response.status_code, 403)
        self.assertIn("register again", response.json()["error"])
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_without_remember_me_expires_at_browser_close(self):
        self.sign_in(
            {"username": "admin", "password": "strong-test-password"},
        )

        self.assertTrue(self.client.session.get_expire_at_browser_close())

    def test_login_with_remember_me_uses_persistent_session(self):
        self.sign_in(
            {
                "username": "admin",
                "password": "strong-test-password",
                "remember_me": True,
            },
        )

        self.assertFalse(self.client.session.get_expire_at_browser_close())

    def test_login_honors_safe_next_destination(self):
        response = self.sign_in(
            {
                "username": "admin",
                "password": "strong-test-password",
                "next": reverse("web_profile"),
            },
        )

        self.assertEqual(response.json(), {"redirect": reverse("web_profile")})

    def test_login_rejects_external_next_destination(self):
        response = self.sign_in(
            {
                "username": "admin",
                "password": "strong-test-password",
                "next": "https://example.net/unsafe",
            },
        )

        self.assertEqual(response.json(), {"redirect": reverse("web_dashboard")})

    def test_member_login_redirects_to_profile(self):
        member = User.objects.create_user(
            username="member-login",
            password="strong-test-password",
            full_name="Member Login",
            phone_number="255700000002",
            role="MEMBER",
        )

        response = self.sign_in(
            {"username": member.username, "password": "strong-test-password"},
        )

        self.assertEqual(response.json(), {"redirect": reverse("web_profile")})

    def test_session_login_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        config = client.get(reverse("login")).context["login_data"]
        payload = {"username": "admin", "password": "strong-test-password"}
        url = reverse("web_session_login")
        self.assertEqual(client.post(url, payload, content_type="application/json").status_code, 403)
        response = client.post(
            url, payload, content_type="application/json", HTTP_X_CSRFTOKEN=config["csrfToken"],
        )
        self.assertEqual(response.json(), {"redirect": reverse("web_dashboard")})
        self.assertEqual(client.session["_auth_user_id"], str(self.user.pk))

    @override_settings(
        EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
        DEFAULT_FROM_EMAIL="Bahasha <noreply@example.com>",
    )
    def test_password_reset_sends_email_for_active_user(self):
        response = self.client.post(
            reverse("web-api-v1:account_recovery_request"),
            {"email": self.user.email},
            content_type="application/json",
        )

        self.assertEqual(response.json()["redirect"], reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("Reset your Bahasha password", mail.outbox[0].subject)
        self.assertIn("/password-reset/", mail.outbox[0].body)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_recovery_requires_csrf_and_consumes_the_browser_reset_session(self):
        client = Client(enforce_csrf_checks=True)
        start = reverse("web-api-v1:account_recovery_request")
        client.get(reverse("password_reset"))
        payload = {"email": self.user.email}
        self.assertEqual(client.post(start, payload, content_type="application/json").status_code, 403)
        headers = {"X-CSRFToken": client.cookies["csrftoken"].value}
        known = client.post(start, payload, content_type="application/json", headers=headers)
        unknown = client.post(start, {"email": "missing@example.com"}, content_type="application/json", headers=headers)
        self.assertEqual(known.json(), unknown.json())
        self.assertEqual(len(mail.outbox), 1)
        link = re.search(r"https?://\S+/password-reset/\S+", mail.outbox[0].body).group()
        redirect = client.get(urlsplit(link).path)
        self.assertEqual(redirect.status_code, 302)
        self.assertIn("/set-password/", redirect["Location"])
        page = client.get(redirect["Location"])
        self.assertContains(page, 'data-mode="confirm"')
        uid = redirect["Location"].split("/")[-3]
        finish = reverse("web-api-v1:account_recovery_confirm", args=[uid])
        data = {"new_password1": "a-Strong-New-Password-456!", "new_password2": "a-Strong-New-Password-456!"}
        self.assertEqual(Client().post(finish, data).status_code, 409)
        self.assertEqual(client.post(finish, data).status_code, 403)
        mismatch = client.post(finish, data | {"new_password2": "bad"}, headers=headers)
        self.assertEqual(mismatch.status_code, 422)
        self.assertEqual(client.post(finish, data, headers=headers).json()["redirect"], reverse("password_reset_complete"))
        self.assertEqual(client.post(finish, data, headers=headers).status_code, 409)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(data["new_password1"]))

    def test_member_can_change_password_and_keep_their_browser_session(self):
        self.user.role = "MEMBER"
        self.user.save(update_fields=["role"])
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("web-api-v1:session")).status_code, 403)
        self.assertEqual(self.client.get(reverse("web-api-v1:account_session")).json()["navigation"], [])
        self.assertContains(self.client.get(reverse("web_profile")), reverse("web-api-v1:account_profile"))
        url = reverse("web-api-v1:account_password_change")
        payload = {"old_password": "strong-test-password", "new_password1": "Long-Acct-Password-42!",
                   "new_password2": "Long-Acct-Password-42!"}
        response = self.client.post(url, payload | {"old_password": "incorrect"}, content_type="application/json")
        self.assertEqual(response.status_code, 422)
        self.assertIn("old_password", response.json()["errors"])
        self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, 200)
        self.assertEqual(self.client.get(reverse("web-api-v1:account_profile")).status_code, 200)

    def test_login_page_exposes_password_recovery(self):
        response = self.client.get(reverse("login"))

        self.assertEqual(response.context["login_data"]["resetUrl"], reverse("password_reset"))
        self.assertContains(response, 'id="react-login"')
        self.assertNotContains(response, "<form")

    def test_public_recovery_status_pages_mount_react_without_a_submit_route(self):
        for route, mode, args in (
            ("password_reset_done", "sent", []),
            ("password_reset_complete", "complete", []),
            ("password_reset_confirm", "invalid", ["invalid", "invalid-token"]),
        ):
            with self.subTest(mode=mode):
                response = self.client.get(reverse(route, args=args))
                self.assertContains(response, f'data-mode="{mode}" data-submit=""')
                self.assertNotContains(response, "invalid-token")
                self.assertIn("no-store", response["Cache-Control"])

    def test_logout_requires_post(self):
        self.client.force_login(self.user)

        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), reverse("login"))


class ProfilePictureTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media_directory.cleanup)

        self.user = User.objects.create_user(
            username="profile-user",
            password="strong-test-password",
            full_name="Profile User",
            phone_number="255700000099",
            role="ADMIN",
        )
        self.client.force_login(self.user)

    @staticmethod
    def profile_picture():
        image_data = BytesIO()
        Image.new("RGB", (64, 64), color=(45, 27, 105)).save(image_data, "PNG")
        return SimpleUploadedFile(
            "avatar.png",
            image_data.getvalue(),
            content_type="image/png",
        )

    def test_user_can_upload_and_view_private_profile_picture(self):
        response = self.client.post(
            reverse("web-api-v1:account_profile_update"),
            {
                "full_name": self.user.full_name,
                "phone_number": self.user.phone_number,
                "profile_picture": self.profile_picture(),
            },
        )

        self.assertEqual(response.json()["redirect"], reverse("web_profile"))
        self.user.refresh_from_db()
        self.assertEqual(self.user.phone_number, "+255700000099")
        self.assertTrue(self.user.profile_picture.name.startswith("profile_pictures/user_"))

        picture_response = self.client.get(reverse("web_profile_picture"))
        self.assertEqual(picture_response.status_code, 200)
        self.assertEqual(picture_response["Content-Type"], "image/png")
        self.assertEqual(picture_response["Cache-Control"], "private, no-store")
        picture_response.close()

    def test_profile_picture_requires_authentication(self):
        self.client.logout()

        response = self.client.get(reverse("web_profile_picture"))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('web_profile_picture')}",
        )

    def test_user_can_remove_profile_picture_and_stored_file(self):
        upload_response = self.client.post(
            reverse("web-api-v1:account_profile_update"),
            {
                "full_name": self.user.full_name,
                "phone_number": self.user.phone_number,
                "profile_picture": self.profile_picture(),
            },
        )
        self.assertEqual(upload_response.status_code, 200)
        self.user.refresh_from_db()
        stored_name = self.user.profile_picture.name
        storage = self.user.profile_picture.storage
        self.assertTrue(storage.exists(stored_name))

        response = self.client.post(
            reverse("web-api-v1:account_profile_update"),
            {
                "full_name": self.user.full_name,
                "phone_number": self.user.phone_number,
                "remove_picture": "on",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.user.refresh_from_db()
        self.assertFalse(self.user.profile_picture)
        self.assertFalse(storage.exists(stored_name))
        self.assertEqual(self.client.get(reverse("web_profile_picture")).status_code, 404)


class UserManagementTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="USR-001",
            church_name="User Test Church",
        )
        self.other_church = Church.objects.create(
            church_code="USR-002",
            church_name="Other User Church",
        )
        self.admin = User.objects.create_user(
            username="user-admin",
            password="strong-test-password",
            full_name="User Administrator",
            phone_number="255700000110",
            role="ADMIN",
            church=self.church,
        )
        self.member = User.objects.create_user(
            username="managed-member",
            password="strong-test-password",
            full_name="Managed Member",
            phone_number="255700000111",
            role="MEMBER",
            church=self.church,
        )
        self.other_user = User.objects.create_user(
            username="other-user",
            password="strong-test-password",
            full_name="Other User",
            phone_number="255700000112",
            role="MEMBER",
            church=self.other_church,
        )
        self.client.force_login(self.admin)

    def test_user_list_has_status_column_and_is_scoped_to_church(self):
        response = self.client.get(reverse("web_users"))

        url = reverse("web-api-v1:account_directory")
        self.assertContains(response, url)
        rows = self.client.get(url).json()["items"]
        self.assertIn(self.member.pk, {row["id"] for row in rows})
        self.assertNotIn(self.other_user.pk, {row["id"] for row in rows})

    def test_user_list_only_offers_reset_for_an_eligible_account(self):
        url = reverse("web-api-v1:account_directory")
        self.assertFalse(self.client.get(url, {"q": self.member.username}).json()["items"][0]["reset_available"])
        self.member.email = "managed@example.com"
        self.member.save(update_fields=["email"])
        self.assertTrue(self.client.get(url, {"q": self.member.username}).json()["items"][0]["reset_available"])

    def test_user_filters_by_role_and_account_state(self):
        self.member.is_active = False
        self.member.save(update_fields=["is_active"])

        response = self.client.get(
            reverse("web-api-v1:account_directory"),
            {"role": "MEMBER", "account_status": "inactive"},
        )

        self.assertEqual([row["id"] for row in response.json()["items"]], [self.member.pk])

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_password_reset_requires_post_and_sends_secure_link(self):
        url = reverse("web-api-v1:account_action", args=[self.member.id])
        original_password = self.member.password
        self.member.email = "member@example.com"
        self.member.save(update_fields=["email"])
        self.other_user.email = self.member.email
        self.other_user.save(update_fields=["email"])

        self.assertEqual(self.client.get(url).status_code, 405)
        self.assertEqual(self.client.post(url, {"action": "reset"}, content_type="application/json").status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual(self.member.password, original_password)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("password-reset", mail.outbox[0].body)
        self.assertIn(self.member.full_name, mail.outbox[0].body)
        self.assertNotIn(self.other_user.full_name, mail.outbox[0].body)

    def test_user_creation_sets_the_submitted_password(self):
        response = self.client.post(
            reverse("web-api-v1:account_create"),
            {
                "full_name": "New Finance User",
                "username": "new-finance-user",
                "phone_country_code": "255",
                "phone_number": "700000113",
                "church": self.church.id,
                "role": ["FINANCE_OFFICER", "AUDITOR"],
                "is_active": True,
                "password1": "N4!vQ8@zL2#p",
                "password2": "N4!vQ8@zL2#p",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 201, response.content)
        created_user = User.objects.get(username="new-finance-user")
        self.assertTrue(created_user.check_password("N4!vQ8@zL2#p"))
        self.assertFalse(created_user.check_password("Password123"))
        self.assertEqual(created_user.system_roles, {"FINANCE_OFFICER", "AUDITOR"})

    def test_user_creation_rejects_mismatched_passwords(self):
        response = self.client.post(
            reverse("web-api-v1:account_create"),
            {
                "full_name": "Mismatched Password",
                "username": "mismatched-password",
                "phone_country_code": "255",
                "phone_number": "700000114",
                "church": self.church.id,
                "role": ["MEMBER"],
                "is_active": True,
                "password1": "Secure-Password-2026!",
                "password2": "Different-Password-2026!",
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("The two passwords do not match.", response.json()["errors"]["password2"])
        self.assertFalse(User.objects.filter(username="mismatched-password").exists())

    def test_user_edit_keeps_the_existing_password(self):
        password_hash = self.member.password

        get_response = self.client.get(
            reverse("web-api-v1:account_update_form", args=[self.member.id])
        )
        self.assertNotIn("password1", get_response.json()["fields"])
        self.assertNotIn("password2", get_response.json()["fields"])
        self.assertTrue(get_response.json()["fields"]["email"]["disabled"])
        self.member.email = "original@example.com"
        self.member.save(update_fields=["email"])

        response = self.client.post(
            reverse("web-api-v1:account_update", args=[self.member.id]),
            {
                "full_name": "Updated Managed Member",
                "username": self.member.username,
                "email": "other-address@example.com",
                "phone_country_code": "255",
                "phone_number": "700000111",
                "church": self.church.id,
                "role": ["MEMBER", "FINANCE_OFFICER"],
                "is_active": True,
            },
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200, response.content)
        self.member.refresh_from_db()
        self.assertEqual(self.member.password, password_hash)
        self.assertEqual(self.member.email, "original@example.com")
        self.assertEqual(self.member.system_roles, {"MEMBER", "FINANCE_OFFICER"})
        filtered = self.client.get(reverse("web-api-v1:account_directory"), {"role": "FINANCE_OFFICER"})
        self.assertEqual([row["id"] for row in filtered.json()["items"]], [self.member.pk])

    def test_actions_reject_foreign_accounts_and_self_deactivation(self):
        endpoint = lambda account: reverse("web-api-v1:account_action", args=[account.pk])
        action = {"action": "deactivate"}
        self.assertEqual(self.client.post(endpoint(self.other_user), action, content_type="application/json").status_code, 404)
        self.assertEqual(self.client.post(endpoint(self.admin), action, content_type="application/json").status_code, 409)
        self.assertEqual(self.client.post(endpoint(self.member), action, content_type="application/json").status_code, 200)
        self.member.refresh_from_db()
        self.assertFalse(self.member.is_active)

    def test_additional_roles_grant_only_their_permissions(self):
        self.member.additional_roles = ["FINANCE_OFFICER", "CONGREGATION_ELDER"]
        self.member.save()
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse("web_contribution_create")).status_code, 200)
        self.assertEqual(self.client.get(reverse("web_members")).status_code, 200)
        self.assertEqual(self.client.get(reverse("web_users")).status_code, 403)
        self.member.additional_roles = ["CONGREGATION_ELDER"]
        self.member.save()
        self.assertEqual(self.client.get(reverse("web_contribution_create")).status_code, 403)

    def test_member_role_can_be_additional_for_mobile_access(self):
        self.member.role = "FINANCE_OFFICER"
        self.member.additional_roles = ["MEMBER"]
        self.member.save()
        profile = Member.objects.create(
            user=self.member, church=self.church, bahasha_number="MULTI-ROLE",
            approval_status="APPROVED",
        )
        self.assertEqual(active_member_for_user(self.member), profile)

    def test_elder_cannot_modify_member_with_staff_permissions(self):
        self.member.additional_roles = ["FINANCE_OFFICER"]
        self.member.save()
        profile = Member.objects.create(
            user=self.member, church=self.church, bahasha_number="PROTECTED-ROLE",
        )
        self.admin.role = "CONGREGATION_ELDER"
        self.admin.save()
        self.assertEqual(self.client.get(reverse("web_member_detail", args=[profile.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("web_member_edit", args=[profile.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("web_member_reject", args=[profile.pk])).status_code, 403)
