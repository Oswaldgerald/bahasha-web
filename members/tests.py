from io import BytesIO
from datetime import timedelta
from tempfile import TemporaryDirectory

from PIL import Image
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from audit_logs.models import AuditLog
from churches.models import Church, ChurchGroup
from jumuiya.models import Jumuiya
from users.models import User

from .forms import MemberCreateForm, MemberEditForm
from .csv_io import MemberCsvImportError, import_members_csv
from .models import ApplicationAccessCode, Member
from .services import approve_member, create_member, reject_member


class MemberServiceTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="MEM-001",
            church_name="Member Test Church",
        )
        self.other_church = Church.objects.create(
            church_code="MEM-002",
            church_name="Other Test Church",
        )
        self.jumuiya = Jumuiya.objects.create(
            church=self.church,
            name="St Monica",
        )
        self.other_jumuiya = Jumuiya.objects.create(
            church=self.other_church,
            name="St Peter",
        )
        self.choir = ChurchGroup.objects.create(church=self.church, name="Choir")
        self.other_group = ChurchGroup.objects.create(
            church=self.other_church,
            name="ICT",
        )

    def member_data(self, **overrides):
        return {
            "username": "new-member",
            "full_name": "New Member",
            "phone_number": "255700100001",
            "email": "member@example.com",
            "password": "Strong-Test-Password-2026",
            "church": self.church,
            "jumuiya": self.jumuiya,
            "bahasha_number": "MEM-B-001",
            "gender": "FEMALE",
            "marital_status": "MARRIED",
            "church_groups": [self.choir],
            "demographics": "Adult",
            "approval_status": "PENDING",
        } | overrides

    def assert_login_state(self, member, approval_status, *, active):
        """Check the saved member and user agree on approval and access."""
        member.refresh_from_db()
        member.user.refresh_from_db()
        self.assertEqual(member.approval_status, approval_status)
        self.assertIs(member.is_active, active)
        self.assertIs(member.user.is_active, active)

    def test_create_member_rolls_back_user_when_member_is_invalid(self):
        with self.assertRaises(ValidationError):
            create_member(self.member_data(jumuiya=self.other_jumuiya))

        self.assertFalse(User.objects.filter(username="new-member").exists())
        self.assertFalse(Member.objects.filter(bahasha_number="MEM-B-001").exists())

    def test_create_member_rejects_group_from_another_church(self):
        with self.assertRaises(ValidationError):
            create_member(self.member_data(church_groups=[self.other_group]))

        self.assertFalse(User.objects.filter(username="new-member").exists())

    def test_create_member_saves_marital_status_and_groups(self):
        member = create_member(self.member_data())

        self.assertEqual(member.marital_status, "MARRIED")
        self.assertQuerySetEqual(member.church_groups.all(), [self.choir])

    def test_approval_and_rejection_keep_login_state_in_sync(self):
        member = create_member(self.member_data())
        self.assertFalse(member.is_active)
        self.assertFalse(member.user.is_active)

        approve_member(member)
        self.assert_login_state(member, "APPROVED", active=True)
        self.assertIsNotNone(member.approved_at)

        reject_member(member)
        self.assert_login_state(member, "REJECTED", active=False)
        self.assertIsNone(member.approved_at)


class MemberFormTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media_directory.cleanup)
        self.church = Church.objects.create(
            church_code="FORM-001",
            church_name="Form Test Church",
        )
        self.other_church = Church.objects.create(
            church_code="FORM-002",
            church_name="Other Form Church",
        )
        self.jumuiya = Jumuiya.objects.create(church=self.church, name="St Anne")
        self.other_jumuiya = Jumuiya.objects.create(
            church=self.other_church,
            name="St Mark",
        )
        self.choir = ChurchGroup.objects.create(church=self.church, name="Choir")
        self.other_group = ChurchGroup.objects.create(
            church=self.other_church,
            name="ICT",
        )
        self.admin = User.objects.create_user(
            username="member-admin",
            password="Strong-Test-Password-2026",
            full_name="Member Administrator",
            phone_number="255700100010",
            role="ADMIN",
            church=self.church,
        )

    def form_data(self, **overrides):
        return {
            "username": "form-member",
            "full_name": "Form Member",
            "phone_country_code": "255",
            "phone_number": "0700100011",
            "email": "form-member@example.com",
            "password": "Strong-Test-Password-2026",
            "church": str(self.church.id),
            "jumuiya": str(self.jumuiya.id),
            "bahasha_number": " 1001 ",
            "gender": "MALE",
            "marital_status": "SINGLE",
            "church_groups": [str(self.choir.id)],
            "demographics": "Youth",
            "approval_status": "APPROVED",
        } | overrides

    def save_new_member(self, files=None):
        """Create a member through a form that must be valid."""
        form = MemberCreateForm(self.form_data(), files, request_user=self.admin)
        self.assertTrue(form.is_valid(), form.errors)
        return form.save()

    @staticmethod
    def profile_picture():
        image_data = BytesIO()
        Image.new("RGB", (64, 64), color=(45, 27, 105)).save(image_data, "PNG")
        return SimpleUploadedFile(
            "member.png",
            image_data.getvalue(),
            content_type="image/png",
        )

    def test_create_form_scopes_church_and_jumuiya_to_administrator(self):
        form = MemberCreateForm(request_user=self.admin)

        self.assertQuerySetEqual(form.fields["church"].queryset, [self.church])
        self.assertQuerySetEqual(form.fields["jumuiya"].queryset, [self.jumuiya])
        self.assertQuerySetEqual(form.fields["church_groups"].queryset, [self.choir])
        self.assertEqual(
            form.fields["phone_country_code"].choices[0],
            ("255", "Tanzania (+255)"),
        )

    def test_profile_details_persist_on_create_and_edit(self):
        data = self.form_data(
            date_of_birth="1990-09-03", is_baptized="true", is_confirmed="false",
            residence_area="Kinondoni", residence_directions="Near the primary school",
            participates_online_only="on",
        )
        form = MemberCreateForm(data, request_user=self.admin)
        self.assertTrue(form.is_valid(), form.errors)
        member = form.save()
        member.refresh_from_db()
        self.assertEqual(member.date_of_birth.isoformat(), "1990-09-03")
        self.assertIs(member.is_baptized, True)
        self.assertIs(member.is_confirmed, False)
        self.assertTrue(member.participates_online_only)

        data.update(residence_street="Mbuyuni Road", is_active="on")
        edit = MemberEditForm(data, member=member, request_user=self.admin)
        self.assertTrue(edit.is_valid(), edit.errors)
        edit.save()
        member.refresh_from_db()
        self.assertEqual(member.residence_area, "Kinondoni")
        self.assertEqual(member.residence_street, "Mbuyuni Road")
        self.assertEqual(member.residence_directions, "Near the primary school")

    def test_profile_rejects_future_birth_date(self):
        form = MemberCreateForm(self.form_data(date_of_birth="2999-01-01"), request_user=self.admin)
        self.assertFalse(form.is_valid())
        self.assertIn("date_of_birth", form.errors)

    def test_edit_preserves_existing_inactive_group_but_rejects_new_inactive_group(self):
        member = self.save_new_member()
        self.choir.is_active = False
        self.choir.save()
        unavailable = ChurchGroup.objects.create(church=self.church, name="Retired team", is_active=False)
        data = self.form_data(is_active="on")
        edit = MemberEditForm(data, member=member, request_user=self.admin)
        self.assertTrue(edit.is_valid(), edit.errors)
        self.assertQuerySetEqual(edit.save().church_groups.all(), [self.choir])
        data["church_groups"].append(str(unavailable.pk))
        edit = MemberEditForm(data, member=member, request_user=self.admin)
        self.assertFalse(edit.is_valid())
        self.assertIn("church_groups", edit.errors)

    def test_create_form_rejects_cross_church_jumuiya(self):
        form = MemberCreateForm(
            self.form_data(jumuiya=str(self.other_jumuiya.id)),
            request_user=self.admin,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("jumuiya", form.errors)

    def test_create_form_normalizes_bahasha_number(self):
        member = self.save_new_member()

        self.assertEqual(member.bahasha_number, "1001")
        self.assertIsNotNone(member.approved_at)
        self.assertLessEqual(member.approved_at, timezone.now())

    def test_create_form_saves_photo_and_normalizes_phone_number(self):
        member = self.save_new_member({"profile_picture": self.profile_picture()})

        self.assertEqual(member.user.phone_number, "+255700100011")
        self.assertTrue(member.user.profile_picture.name.startswith("profile_pictures/"))


class MemberViewTests(TestCase):
    def setUp(self):
        self.media_directory = TemporaryDirectory()
        self.settings_override = override_settings(MEDIA_ROOT=self.media_directory.name)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.addCleanup(self.media_directory.cleanup)
        self.church = Church.objects.create(
            church_code="VIEW-001",
            church_name="View Test Church",
        )
        self.other_church = Church.objects.create(
            church_code="VIEW-002",
            church_name="Other View Church",
        )
        self.jumuiya = Jumuiya.objects.create(church=self.church, name="St Luke")
        self.other_jumuiya = Jumuiya.objects.create(
            church=self.other_church,
            name="St Paul",
        )
        self.group = ChurchGroup.objects.create(church=self.church, name="Choir")
        self.other_group = ChurchGroup.objects.create(
            church=self.other_church,
            name="ICT",
        )
        self.admin = User.objects.create_user(
            username="view-admin",
            password="Strong-Test-Password-2026",
            full_name="View Administrator",
            phone_number="255700100020",
            role="ADMIN",
            church=self.church,
        )
        member_user = User.objects.create_user(
            username="view-member",
            password="Strong-Test-Password-2026",
            full_name="View Member",
            phone_number="255700100022",
            role="MEMBER",
            church=self.church,
        )
        image_data = BytesIO()
        Image.new("RGB", (48, 48), color=(75, 59, 143)).save(image_data, "PNG")
        member_user.profile_picture = SimpleUploadedFile(
            "view-member.png",
            image_data.getvalue(),
            content_type="image/png",
        )
        member_user.save(update_fields=["profile_picture"])
        self.member = Member.objects.create(
            user=member_user,
            church=self.church,
            jumuiya=self.jumuiya,
            bahasha_number="VIEW-B-002",
        )
        other_user = User.objects.create_user(
            username="other-member",
            password="Strong-Test-Password-2026",
            full_name="Other Church Member",
            phone_number="255700100021",
            role="MEMBER",
            church=self.other_church,
        )
        self.other_member = Member.objects.create(
            user=other_user,
            church=self.other_church,
            jumuiya=self.other_jumuiya,
            bahasha_number="VIEW-B-001",
        )
        self.client.force_login(self.admin)

    def assert_phone_finds_own_record(self, phone):
        response = self.client.post(reverse("member_registration_lookup"), {"phone_number": phone})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["number"], self.member.bahasha_number)

    def assert_codes_rejected(self, payload, attempts):
        """Submit the same bad code repeatedly and expect every try to fail."""
        for _ in range(attempts):
            self.assertEqual(self.client.post(reverse("member_application_verify"), payload).status_code, 400)

    def assert_other_church_member_hidden(self, route):
        self.assertEqual(self.client.get(reverse(route, args=[self.other_member.pk])).status_code, 404)

    def create_directory_members(self, count):
        for index in range(count):
            user = User.objects.create_user(
                username=f"test-directory-{index}", full_name="Same Name",
                phone_number=f"255701200{index:03d}", role="MEMBER", church=self.church,
            )
            Member.objects.create(
                user=user, church=self.church, bahasha_number=f"DIR-{index}",
                approval_status="APPROVED", is_active=True,
            )

    def test_registration_lookup_only_exposes_the_signed_in_members_record(self):
        url = reverse("member_registration_lookup")
        self.client.logout()
        self.assertEqual(self.client.post(url, {"bahasha_number": self.member.bahasha_number}).status_code, 401)

        self.client.force_login(self.member.user)
        config = self.client.get(reverse("member_registration"), {"tab": "existing"}).context["registration_data"]
        self.assertTrue(config["signedIn"])
        self.assertNotIn("fields", config)
        self.assertEqual(self.client.post(url, {"bahasha_number": self.other_member.bahasha_number}).status_code, 404)
        self.assertEqual(self.client.post(url, {"bahasha_number": "VIEW-B"}).status_code, 404)

        response = self.client.post(url, {"bahasha_number": " view-b-002 "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {
            "number": self.member.bahasha_number,
            "approval": self.member.get_approval_status_display(),
            "active": self.member.is_active,
            "editUrl": reverse("web_profile"),
        })
        self.assertIn("no-store", response["Cache-Control"])

    def test_registration_lookup_accepts_only_the_signed_in_members_registered_phone(self):
        url = reverse("member_registration_lookup")
        self.client.logout()
        self.assertEqual(self.client.post(url, {"phone_number": "0700100022"}).status_code, 401)
        self.client.force_login(self.member.user)
        self.assert_phone_finds_own_record("0700 100 022")
        self.assert_phone_finds_own_record("+255 700 100 022")
        self.assertEqual(self.client.post(url, {"phone_number": self.other_member.user.phone_number}).status_code, 404)
        self.assertEqual(self.client.post(url, {"phone_number": "invalid"}).status_code, 400)
        self.assertEqual(self.client.post(url, {
            "phone_number": "0700100022", "bahasha_number": self.member.bahasha_number,
        }).status_code, 400)

    def test_office_code_allows_one_verification_and_limited_pending_edits(self):
        issue = reverse("member_application_code", args=[self.member.pk])
        verify = reverse("member_application_verify")
        update = reverse("member_application_update")
        confirmed = {"identity_verified": "yes"}
        self.assertEqual(self.client.post(issue).status_code, 400)
        other = reverse("member_application_code", args=[self.other_member.pk])
        self.assertEqual(self.client.post(other, confirmed).status_code, 404)
        issued = self.client.post(issue, confirmed)
        self.assertEqual(issued.status_code, 200)
        code = issued.json()["code"]
        self.assertEqual(len(code), 12)
        self.assertNotEqual(ApplicationAccessCode.objects.get(member=self.member).digest, code)
        self.assertIn("no-store", issued["Cache-Control"])

        applicant = Client(enforce_csrf_checks=True)
        self.assertEqual(applicant.post(verify, {}).status_code, 403)
        applicant.get(reverse("member_registration"))
        headers = {"X-CSRFToken": applicant.cookies["csrftoken"].value}
        self.assertEqual(applicant.post(update, {}, headers=headers).status_code, 403)
        self.assertEqual(applicant.post(verify, {"phone_number": "0700100021", "code": code}, headers=headers).status_code, 400)
        payload = {"phone_number": "0700 100 022", "code": code}
        verified = applicant.post(verify, payload, headers=headers)
        self.assertEqual(verified.status_code, 200)
        self.assertNotIn("_auth_user_id", applicant.session)
        self.assertEqual(verified.json()["approval"], "Pending")
        self.assertNotIn("phone_number", verified.json()["fields"])
        self.assertEqual(applicant.post(verify, payload, headers=headers).status_code, 400)
        result = applicant.post(update, {
            "full_name": "Corrected Name", "education": "Diploma",
            "approval_status": "APPROVED", "phone_number": "0700111111",
        }, headers=headers)
        self.assertEqual(result.status_code, 200, result.content)
        self.member.refresh_from_db()
        self.assertEqual(self.member.user.full_name, "Corrected Name")
        self.assertEqual(self.member.education, "Diploma")
        self.assertEqual(self.member.approval_status, "PENDING")
        self.assertEqual(self.member.user.phone_number, "255700100022")
        self.member.approval_status = "APPROVED"
        self.member.save(update_fields=["approval_status"])
        self.assertEqual(applicant.post(update, {"full_name": "Another Name"}, headers=headers).status_code, 409)

    def test_office_code_expires_and_wrong_guesses_lock_the_code(self):
        issue = reverse("member_application_code", args=[self.member.pk])
        verify = reverse("member_application_verify")
        code = self.client.post(issue, {"identity_verified": "yes"}).json()["code"]
        self.client.logout()
        payload = {"phone_number": "0700100022", "code": code}
        record = ApplicationAccessCode.objects.get(member=self.member)
        ApplicationAccessCode.objects.filter(pk=record.pk).update(expires_at=timezone.now() - timedelta(seconds=1))
        self.assertEqual(self.client.post(verify, payload).status_code, 400)
        ApplicationAccessCode.objects.filter(pk=record.pk).update(expires_at=timezone.now() + timedelta(minutes=5))
        wrong = str((int(code) + 1) % 10**12).zfill(12)
        self.assert_codes_rejected(payload | {"code": wrong}, attempts=5)
        self.assertEqual(self.client.post(verify, payload).status_code, 400)
        record.refresh_from_db()
        self.assertEqual(record.attempts, 5)

    def test_member_pages_do_not_expose_another_church(self):
        list_response = self.client.get(reverse("web-api-v1:member_directory"))
        detail_response = self.client.get(
            reverse("web_member_detail", args=[self.other_member.id])
        )

        self.assertEqual([row["id"] for row in list_response.json()["items"]], [self.member.pk])
        self.assertEqual(detail_response.status_code, 404)

    def test_approvals_queue_is_church_scoped_and_pending_only(self):
        url = reverse("web_member_approvals")
        api_url = reverse("web-api-v1:member_approval_queue")
        self.assertContains(self.client.get(url), api_url)
        response = self.client.get(api_url)
        self.assertEqual([row["id"] for row in response.json()["items"]], [self.member.pk])
        self.assertNotContains(response, self.other_member.user.full_name)
        reject_url = reverse("web_member_reject", args=[self.member.pk])
        self.assertEqual(self.client.get(reject_url).status_code, 405)
        self.assertRedirects(self.client.post(reject_url, {"from_approvals": "1"}), url)
        self.assertEqual(self.client.get(api_url).json()["items"], [])
        self.member.refresh_from_db()
        self.assertEqual(self.member.approval_status, "REJECTED")
        self.client.force_login(self.other_member.user)
        self.assertEqual(self.client.get(url).status_code, 403)

    def test_member_directory_filters_and_stable_pagination(self):
        url = reverse("web-api-v1:member_directory")
        self.create_directory_members(25)
        first = self.client.get(url).json()
        second = self.client.get(url, {"page": 2}).json()
        self.assertEqual((first["count"], first["pages"], len(first["items"])), (26, 2, 25))
        self.assertNotIn(second["items"][0]["id"], {item["id"] for item in first["items"]})
        filtered = self.client.get(url, {"q": "VIEW-B-002", "approval_status": "PENDING"}).json()
        self.assertEqual([row["id"] for row in filtered["items"]], [self.member.pk])
        self.assertEqual(filtered["summary"]["total"], 26)
        self.assertEqual(self.client.get(url, {"q": "Same Name", "activity_status": "inactive"}).json()["count"], 0)

    def test_review_api_requires_csrf_and_rejects_cross_church_and_repeat(self):
        client = Client(enforce_csrf_checks=True)
        url = reverse("web-api-v1:member_review", args=[self.member.pk])
        client.force_login(self.admin)
        self.assertEqual(client.post(url, {"decision": "approve"}, content_type="application/json").status_code, 403)
        client.get(reverse("web_member_approvals"))
        headers = {"X-CSRFToken": client.cookies["csrftoken"].value}
        other_url = reverse("web-api-v1:member_review", args=[self.other_member.pk])
        self.assertEqual(client.post(other_url, {"decision": "approve"}, content_type="application/json", headers=headers).status_code, 404)
        result = client.post(url, {"decision": "approve"}, content_type="application/json", headers=headers)
        self.assertEqual(result.json(), {"approval_status": "APPROVED"})
        self.assertEqual(client.post(url, {"decision": "reject"}, content_type="application/json", headers=headers).status_code, 409)
        self.assertEqual(AuditLog.objects.filter(action="MEMBER_APPROVED").count(), 1)
        self.member.user.refresh_from_db()
        self.assertTrue(self.member.user.is_active)

    def test_member_api_enforces_role_and_protected_account_actions(self):
        url = reverse("web-api-v1:member_directory")
        self.client.logout()
        self.assertEqual(self.client.get(url).status_code, 401)
        self.client.force_login(self.member.user)
        self.assertEqual(self.client.get(url).status_code, 403)
        self.admin.role = "ASSISTANT_PASTOR"
        self.admin.save(update_fields=["role"])
        self.member.user.role = "ADMIN"
        self.member.user.save(update_fields=["role"])
        self.client.force_login(self.admin)
        data = self.client.get(url).json()
        self.assertNotIn("upload", data["links"])
        self.assertNotIn("export", data["links"])
        self.assertIsNone(data["items"][0]["review_url"])
        self.assertIsNone(data["items"][0]["edit_url"])
        response = self.client.post(
            reverse("web-api-v1:member_review", args=[self.member.pk]),
            {"decision": "approve"}, content_type="application/json",
        )
        self.assertEqual(response.status_code, 403)

    def test_member_profile_edit_links_open_matching_form_sections(self):
        detail_url = reverse("web_member_detail", args=[self.member.pk])
        edit_url = reverse("web_member_edit", args=[self.member.pk])
        profile_url = reverse("web-api-v1:member_profile", args=[self.member.pk])
        options_url = reverse("web-api-v1:member_edit_options", args=[self.member.pk])
        self.assertContains(self.client.get(detail_url), profile_url)
        self.assertContains(self.client.get(edit_url), options_url)
        self.assertEqual(self.client.get(profile_url).json()["edit_url"], edit_url)
        self.assertEqual(self.client.get(options_url).json()["fields"]["residence_area"]["value"], "")
        response = self.client.post(reverse("web-api-v1:member_update", args=[self.member.pk]), {
            "username": self.member.user.username, "full_name": self.member.user.full_name,
            "phone_country_code": "255", "phone_number": "700100022",
            "bahasha_number": self.member.bahasha_number, "approval_status": "APPROVED",
            "is_active": "on", "residence_area": "Mbezi",
        })
        self.assertEqual(response.json()["redirect"], detail_url)
        self.assertEqual(self.client.get(profile_url).json()["profile"]["residence_area"], "Mbezi")

    def test_staff_create_with_photo_and_update_without_changing_password(self):
        create = reverse("web-api-v1:member_create")
        payload = {
            "username": "phase-two-member", "password": "Sample-Long-Password-542!",
            "full_name": "Phase Two Member", "phone_country_code": "255",
            "phone_number": "715100055", "bahasha_number": "1002",
            "approval_status": "APPROVED", "church": str(self.other_church.pk),
            "church_groups": [str(self.group.pk)], "is_baptized": "true",
            "baptism_date": "2020-02-10",
        }
        guarded = Client(enforce_csrf_checks=True)
        guarded.force_login(self.admin)
        self.assertEqual(guarded.post(create, payload).status_code, 403)
        self.assertEqual(self.client.post(create, payload | {"jumuiya": self.other_jumuiya.pk}).status_code, 422)
        denied = self.client.post(create, payload | {"is_baptized": "false"}).json()
        self.assertIn("baptism_date", denied["errors"])

        image = BytesIO()
        Image.new("RGB", (24, 24), color="blue").save(image, "PNG")
        response = self.client.post(create, payload | {
            "profile_picture": SimpleUploadedFile("phase-two.png", image.getvalue(), content_type="image/png"),
        })
        self.assertEqual(response.status_code, 201, response.content)
        member = Member.objects.get(pk=response.json()["id"])
        self.assertEqual(member.church_id, self.church.pk)
        self.assertEqual(list(member.church_groups.all()), [self.group])
        profile_url = reverse("web-api-v1:member_profile", args=[member.pk])
        profile = self.client.get(profile_url).json()
        self.assertTrue(profile["profile"]["is_baptized"])
        self.assertEqual(profile["profile"]["baptism_date"], "2020-02-10")
        self.assertEqual(self.client.get(profile["picture_url"]).status_code, 200)
        self.assertContains(self.client.get(profile["links"]["card"]), profile_url)
        options = self.client.get(reverse("web-api-v1:member_edit_options", args=[member.pk])).json()
        self.assertEqual(options["fields"]["church_groups"]["value"], [str(self.group.pk)])
        self.assertEqual(options["fields"]["is_baptized"]["value"], "true")
        self.assertNotIn("password", options["fields"])
        update = reverse("web-api-v1:member_update", args=[member.pk])
        response = self.client.post(update, payload | {"remove_picture": "on", "is_active": "on"})
        self.assertEqual(response.status_code, 200, response.content)
        self.assertIsNone(self.client.get(profile_url).json()["picture_url"])
        member.user.refresh_from_db()
        self.assertTrue(member.user.check_password(payload["password"]))

    def test_member_profile_options_and_card_do_not_cross_churches(self):
        self.assert_other_church_member_hidden("web-api-v1:member_profile")
        self.assert_other_church_member_hidden("web-api-v1:member_edit_options")
        self.assert_other_church_member_hidden("web_member_card")
        self.assertEqual(
            self.client.post(reverse("web-api-v1:member_update", args=[self.other_member.pk]), {}).status_code, 404,
        )

    def test_jumuiya_options_are_limited_to_administrators_church(self):
        own_response = self.client.get(
            reverse("web_member_jumuiya_options"),
            {"church_id": self.church.id},
        )
        other_response = self.client.get(
            reverse("web_member_jumuiya_options"),
            {"church_id": self.other_church.id},
        )

        self.assertEqual(
            own_response.json(),
            {
                "options": [{"value": self.jumuiya.id, "label": self.jumuiya.name}],
                "groups": [{"value": self.group.id, "label": self.group.name}],
            },
        )
        self.assertEqual(other_response.json(), {"options": [], "groups": []})

    def test_member_picture_endpoint_respects_church_scope(self):
        own_response = self.client.get(
            reverse("web_member_profile_picture", args=[self.member.id])
        )
        other_response = self.client.get(
            reverse("web_member_profile_picture", args=[self.other_member.id])
        )

        self.assertEqual(own_response.status_code, 200)
        self.assertEqual(own_response["Content-Type"], "image/png")
        self.assertTrue(b"".join(own_response.streaming_content))
        self.assertEqual(other_response.status_code, 404)


class MemberRegistrationTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="REG", church_name="Registration Church")
        self.inactive_church = Church.objects.create(
            church_code="INACTIVE-REG", church_name="Inactive Registration Church", is_active=False,
        )
        self.url = reverse("member_registration")
        self.submit_url = reverse("web_member_registration_create")
        self.password = "Example-Registration-2026!"
        self.payload = {
            "username": "new-msharika", "full_name": "New Member",
            "phone_country_code": "255", "phone_number": "712300878",
            "password": self.password, "password_confirmation": self.password,
            "residence_area": "Kinondoni",
        }

    def test_login_links_to_registration_and_prefills_only_active_church(self):
        login = self.client.get(reverse("login"))
        self.assertEqual(login.context["login_data"]["registerUrl"], self.url)
        response = self.client.get(self.url)
        self.assertContains(response, "frontend/registration.js")
        self.assertContains(response, 'id="react-registration"')
        self.assertNotContains(response, "<form")
        self.assertNotIn("church", response.context["registration_data"]["fields"])
        self.assertNotContains(response, self.inactive_church.church_name)
        self.assertNotContains(response, 'name="church"')
        self.assertNotContains(response, self.church.church_name)

    def test_registration_shows_church_choice_for_multiple_active_churches(self):
        self.inactive_church.is_active = True
        self.inactive_church.save(update_fields=["is_active"])
        response = self.client.get(self.url)
        self.assertIn("church", response.context["registration_data"]["choices"])
        self.assertContains(response, self.church.church_name)
        self.assertContains(response, self.inactive_church.church_name)

    def test_registration_displays_not_married_with_existing_choice_value(self):
        config = self.client.get(self.url).context["registration_data"]
        self.assertIn(["SINGLE", "Not Married"], config["choices"]["marital_status"])
        self.assertNotIn(["SINGLE", "Single"], config["choices"]["marital_status"])

    def test_public_jumuiya_choices_include_only_active_communities_of_active_churches(self):
        local = Jumuiya.objects.create(church=self.church, name="St Monica")
        Jumuiya.objects.create(church=self.church, name="Closed community", is_active=False)
        Jumuiya.objects.create(church=self.inactive_church, name="Inactive church community")
        config = self.client.get(self.url).context["registration_data"]
        self.assertIn("jumuiya", config["fields"])
        self.assertEqual(config["fixedChurch"], str(self.church.pk))
        self.assertEqual(config["communities"], {str(self.church.pk): [[str(local.pk), local.name]]})

    def assert_registers_with_jumuiya(self, *, online, **extra):
        """Register with a chosen Jumuiya and check what was saved."""
        local = Jumuiya.objects.create(church=self.church, name="St Monica")
        response = self.client.post(self.submit_url, self.payload | {"jumuiya": local.pk} | extra)
        self.assertEqual(response.status_code, 201, response.json())
        member = Member.objects.get(user__username=self.payload["username"])
        self.assertEqual(member.jumuiya, local)
        self.assertEqual(member.participates_online_only, online)

    def test_in_person_registration_can_select_a_jumuiya(self):
        self.assert_registers_with_jumuiya(online=False)

    def test_online_registration_can_select_a_jumuiya(self):
        self.assert_registers_with_jumuiya(online=True, participates_online_only="on")

    def test_registration_rejects_jumuiya_from_another_church(self):
        self.inactive_church.is_active = True
        self.inactive_church.save(update_fields=["is_active"])
        other = Jumuiya.objects.create(church=self.inactive_church, name="Other community")
        response = self.client.post(self.submit_url, self.payload | {"church": self.church.pk, "jumuiya": other.pk})
        self.assertEqual(response.status_code, 422)
        self.assertIn("jumuiya", response.json()["errors"])

    def test_registration_confirmation_mounts_react_only_after_submission(self):
        complete = reverse("member_registration_complete")
        self.assertRedirects(self.client.get(complete), self.url)
        self.assertEqual(self.client.post(self.submit_url, self.payload).status_code, 201)
        self.assertEqual(self.client.post(complete).status_code, 405)
        response = self.client.get(complete)
        self.assertContains(response, 'id="public-auth-root" data-mode="registration"')
        self.assertContains(response, "frontend/recovery.js")
        self.assertContains(response, f'data-login="{reverse("login")}"')
        self.assertNotContains(response, self.payload["username"])
        self.assertNotContains(response, "public-auth-csrf")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertRedirects(self.client.get(complete), self.url)

    def test_application_ignores_staff_fields_and_requires_approval_to_sign_in(self):
        response = self.client.post(self.submit_url, self.payload | {
            "church": self.inactive_church.pk, "approval_status": "APPROVED",
            "role": "ADMIN", "bahasha_number": "CLAIMED", "is_active": "on",
            "gender": "FEMALE", "marital_status": "MARRIED", "date_of_birth": "1995-04-03",
            "is_baptized": "true", "is_confirmed": "false", "participates_online_only": "on",
            "birthplace": "Moshi", "baptism_date": "2002-06-10",
            "education": "Diploma", "occupation": "Teacher", "workplace": "Example School",
            "professional_skills": "Teaching", "volunteer_interest": "true",
            "residence_neighborhood": "Mbuyuni", "residence_street": "Example Road",
            "residence_house_number": "14A", "residence_directions": "Near the school",
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["redirect"], reverse("member_registration_complete"))
        member = Member.objects.get(user__username=self.payload["username"])
        self.assertEqual(member.church, self.church)
        self.assertEqual(member.user.role, "MEMBER")
        self.assertEqual(member.approval_status, "PENDING")
        self.assertEqual(member.bahasha_number, "1")
        self.assertEqual(member.residence_area, "Kinondoni")
        self.assertEqual(member.gender, "FEMALE")
        self.assertEqual(member.marital_status, "MARRIED")
        self.assertEqual(member.date_of_birth.isoformat(), "1995-04-03")
        self.assertIs(member.is_baptized, True)
        self.assertEqual(member.birthplace, "Moshi")
        self.assertEqual(member.baptism_date.isoformat(), "2002-06-10")
        self.assertEqual(member.education, "Diploma")
        self.assertEqual(member.occupation, "Teacher")
        self.assertEqual(member.workplace, "Example School")
        self.assertEqual(member.professional_skills, "Teaching")
        self.assertIs(member.volunteer_interest, True)
        self.assertIs(member.is_confirmed, False)
        self.assertTrue(member.participates_online_only)
        self.assertEqual(member.residence_neighborhood, "Mbuyuni")
        self.assertEqual(member.residence_street, "Example Road")
        self.assertEqual(member.residence_house_number, "14A")
        self.assertEqual(member.residence_directions, "Near the school")
        self.assertFalse(member.is_active)
        self.assertFalse(self.client.login(username=member.user.username, password=self.password))
        staff = User.objects.create_user(
            username="registration-admin", full_name="Registration Staff",
            phone_number="+255712300879", role="ADMIN", church=self.church,
        )
        self.client.force_login(staff)
        queue_url = reverse("web_member_approvals")
        approve_url = reverse("web_member_approve", args=[member.pk])
        queue_api = reverse("web-api-v1:member_approval_queue")
        self.assertEqual(self.client.get(queue_api).json()["items"][0]["id"], member.pk)
        profile = self.client.get(reverse("web-api-v1:member_profile", args=[member.pk])).json()
        self.assertEqual(profile["review_url"], reverse("web-api-v1:member_review", args=[member.pk]))
        self.assertRedirects(
            self.client.post(approve_url, {"from_approvals": "1"}),
            queue_url,
        )
        self.assertEqual(self.client.get(queue_api).json()["items"], [])
        self.client.logout()
        self.assertTrue(self.client.login(username=member.user.username, password=self.password))

    def test_registration_validates_church_dates_and_accepts_optional_photo(self):
        response = self.client.post(self.submit_url, self.payload | {
            "is_confirmed": "false", "confirmation_date": "2020-01-01",
        })
        self.assertContains(response, "Remove this date or change the answer to Yes.", status_code=422)
        self.assertFalse(Member.objects.exists())
        image = BytesIO()
        Image.new("RGB", (32, 32)).save(image, format="PNG")
        response = self.client.post(self.submit_url, self.payload | {
            "profile_picture": SimpleUploadedFile("portrait.png", image.getvalue(), "image/png"),
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["redirect"], reverse("member_registration_complete"))
        member = Member.objects.get()
        self.assertTrue(member.user.profile_picture.name.endswith(".png"))
        with self.settings(DEBUG=True):
            self.assertEqual(self.client.get(member.user.profile_picture.url).status_code, 404)
        self.assertEqual(
            self.client.get(reverse("web_member_profile_picture", args=[member.pk])).status_code,
            302,
        )

    def test_registration_rejects_future_birth_date(self):
        response = self.client.post(self.submit_url, self.payload | {"date_of_birth": "2999-01-01"})
        self.assertContains(response, "Date of birth cannot be in the future", status_code=422)
        self.assertFalse(Member.objects.exists())

    def test_registration_validates_password_and_requires_an_active_church(self):
        response = self.client.post(self.submit_url, self.payload | {"password_confirmation": "different"})
        self.assertContains(response, "Passwords do not match", status_code=422)
        self.assertFalse(Member.objects.exists())
        self.church.is_active = False
        self.church.save()
        self.assertContains(self.client.post(self.submit_url, self.payload), "Registration is unavailable", status_code=409)
        self.assertFalse(Member.objects.exists())

    def test_registration_endpoint_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        config = client.get(self.url).context["registration_data"]
        self.assertEqual(client.post(self.submit_url, self.payload).status_code, 403)
        response = client.post(self.submit_url, self.payload, HTTP_X_CSRFTOKEN=config["csrfToken"])
        self.assertEqual(response.status_code, 201)


class MemberCsvTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="CSV-001",
            church_name="CSV Test Church",
        )
        self.other_church = Church.objects.create(
            church_code="CSV-002",
            church_name="Other CSV Church",
        )
        self.jumuiya = Jumuiya.objects.create(
            church=self.church,
            name="St CSV",
        )
        self.admin = User.objects.create_user(
            username="csv-admin",
            password="Strong-Test-Password-2026",
            full_name="CSV Administrator",
            phone_number="255700100030",
            role="ADMIN",
            church=self.church,
        )
        self.client.force_login(self.admin)

    @staticmethod
    def csv_file(rows, headers=None):
        headers = headers or (
            "full_name,phone_number,email,church_code,jumuiya,bahasha_number,"
            "gender,marital_status,demographics,approval_status,is_active"
        )
        content = headers + "\n" + "\n".join(rows) + "\n"
        return SimpleUploadedFile(
            "members.csv",
            content.encode("utf-8"),
            content_type="text/csv",
        )

    def test_csv_import_generates_account_and_excludes_church_groups(self):
        uploaded_file = self.csv_file(
            [
                "Imported Member,0712345678,imported@example.com,CSV-001,"
                "St CSV,CSV-B-001,Female,Not Married,Adult,Approved,Yes"
            ]
        )

        result = import_members_csv(uploaded_file, self.admin)

        member = Member.objects.get(bahasha_number="CSV-B-001")
        self.assertEqual(result.imported_count, 1)
        self.assertEqual(member.user.full_name, "Imported Member")
        self.assertEqual(member.user.phone_number, "+255712345678")
        self.assertTrue(member.user.username.startswith("member_csv_b_001"))
        self.assertFalse(member.user.has_usable_password())
        self.assertEqual(member.jumuiya, self.jumuiya)
        self.assertEqual(member.marital_status, "SINGLE")
        self.assertEqual(member.get_marital_status_display(), "Not Married")
        self.assertFalse(member.church_groups.exists())

    def test_csv_import_rolls_back_every_row_when_one_row_is_invalid(self):
        uploaded_file = self.csv_file(
            [
                "Valid Member,0712345678,,CSV-001,,CSV-B-010,Male,Single,,,Yes",
                "Invalid Member,0712345678,,CSV-001,,CSV-B-011,Male,Single,,,Yes",
            ]
        )

        with self.assertRaises(MemberCsvImportError) as context:
            import_members_csv(uploaded_file, self.admin)

        self.assertEqual(context.exception.errors[0]["row"], 3)
        self.assertFalse(Member.objects.filter(bahasha_number="CSV-B-010").exists())
        self.assertFalse(Member.objects.filter(bahasha_number="CSV-B-011").exists())

    def test_csv_export_is_church_scoped_and_excludes_credentials_and_groups(self):
        own_user = User.objects.create_user(
            username="private-own-username",
            password="Private-Password-2026",
            full_name="Exported Member",
            phone_number="255700100031",
            role="MEMBER",
            church=self.church,
        )
        Member.objects.create(
            user=own_user,
            church=self.church,
            bahasha_number="CSV-B-020",
        )
        other_user = User.objects.create_user(
            username="other-private-username",
            password="Other-Password-2026",
            full_name="Other Export Member",
            phone_number="255700100032",
            role="MEMBER",
            church=self.other_church,
        )
        Member.objects.create(
            user=other_user,
            church=self.other_church,
            bahasha_number="CSV-B-021",
        )

        response = self.client.get(reverse("web_member_csv_export"))
        content = response.content.decode("utf-8-sig")

        self.assertEqual(response.status_code, 200)
        self.assertIn("Exported Member", content)
        self.assertNotIn("Other Export Member", content)
        self.assertNotIn("username", content.splitlines()[0])
        self.assertNotIn("password", content.splitlines()[0])
        self.assertNotIn("church_groups", content.splitlines()[0])
        self.assertNotIn("private-own-username", content)

    def test_csv_template_contains_headers_only(self):
        response = self.client.get(reverse("web_member_csv_template"))
        lines = response.content.decode("utf-8-sig").splitlines()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(lines), 1)
        self.assertIn("full_name", lines[0])
        self.assertNotIn("username", lines[0])

    def test_csv_upload_view_imports_valid_file(self):
        uploaded_file = self.csv_file(
            ["View Import,0712345680,,CSV-001,,CSV-B-030,Male,Single,,,Yes"]
        )

        response = self.client.post(
            reverse("web-api-v1:member_csv_upload"),
            {"file": uploaded_file},
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json()["redirect"], reverse("web_members"))
        self.assertTrue(Member.objects.filter(bahasha_number="CSV-B-030").exists())

    def test_csv_api_reports_row_errors_without_saving_partial_import(self):
        response = self.client.post(reverse("web-api-v1:member_csv_upload"), {"file": self.csv_file([
            "Valid Row,0712345680,,CSV-001,,CSV-B-031,Male,Single,,,Yes",
            "Invalid Row,bad-phone,,CSV-001,,CSV-B-032,Male,Single,,,Yes",
        ])})
        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["rows"][0]["row"], 3)
        self.assertFalse(Member.objects.filter(bahasha_number="CSV-B-031").exists())
        template = self.client.get(reverse("web-api-v1:member_csv_template_download"))
        self.assertIn("text/csv", template["Content-Type"])
        self.assertIn("bahasha_number", template.content.decode("utf-8-sig"))

    def test_csv_upload_view_uses_custom_bilingual_file_control(self):
        response = self.client.get(reverse("web_member_csv_import"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("web-api-v1:member_csv_upload"))
        config = self.client.get(reverse("web-api-v1:member_csv_options")).json()
        self.assertEqual(config["max_rows"], 5000)
        self.assertNotIn("password", config["columns"])

    def test_member_role_cannot_import_or_export_bulk_member_data(self):
        member_user = User.objects.create_user(
            username="csv-member",
            password="Strong-Test-Password-2026",
            full_name="CSV Member",
            phone_number="255700100033",
            role="MEMBER",
            church=self.church,
        )
        self.client.force_login(member_user)

        export_response = self.client.get(reverse("web_member_csv_export"))
        import_response = self.client.get(reverse("web_member_csv_import"))

        self.assertEqual(export_response.status_code, 403)
        self.assertEqual(import_response.status_code, 403)
