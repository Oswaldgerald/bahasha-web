"""Test step checks, group choices, and members' own detail updates."""

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from audit_logs.models import AuditLog
from churches.models import Church, ChurchGroup
from members.models import Member
from users.models import User


class MemberDetailsTestCase(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="DET-1", church_name="Details Church")
        self.admin = self.create_user("details-admin", "+255700200001", "ADMIN")
        self.member = Member.objects.create(
            user=self.create_user("details-member", "+255700200002", "MEMBER"),
            church=self.church, bahasha_number="DET-1", approval_status="APPROVED",
        )

    def create_user(self, username, phone, role, church=None):
        return User.objects.create_user(
            username=username, full_name=username, phone_number=phone, role=role, church=church or self.church,
        )


class MemberStepCheckTests(MemberDetailsTestCase):
    create_url = "web-api-v1:member_create_check"

    def test_check_reports_step_errors_without_saving(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse(self.create_url), {
            "full_name": "New Member", "phone_country_code": "255", "phone_number": "0700200002",
            "date_of_birth": "2999-01-01",
        })
        errors = response.json()["errors"]
        self.assertEqual(response.status_code, 200)
        self.assertEqual(errors["phone_number"], ["Phone number already exists."])
        self.assertEqual(errors["date_of_birth"], ["Date of birth cannot be in the future."])
        self.assertEqual(Member.objects.count(), 1)

    def test_edit_check_accepts_the_members_own_phone(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("web-api-v1:member_update_check", args=[self.member.pk]), {
            "full_name": "Details Member", "phone_country_code": "255", "phone_number": "700200002",
        })
        self.assertNotIn("phone_number", response.json()["errors"])

    def test_checks_require_member_management_and_church_scope(self):
        self.client.force_login(self.member.user)
        self.assertEqual(self.client.post(reverse(self.create_url)).status_code, 403)
        other = Church.objects.create(church_code="DET-2", church_name="Other Church")
        self.client.force_login(self.create_user("other-admin", "+255700200003", "ADMIN", other))
        url = reverse("web-api-v1:member_update_check", args=[self.member.pk])
        self.assertEqual(self.client.post(url).status_code, 404)


class ChurchGroupChoiceTests(MemberDetailsTestCase):
    def test_unanswered_questions_are_empty_without_an_unknown_choice(self):
        self.client.force_login(self.admin)
        form = self.client.get(reverse("web-api-v1:member_edit_options", args=[self.member.pk])).json()
        for name in ("is_baptized", "is_confirmed", "volunteer_interest"):
            with self.subTest(name=name):
                self.assertEqual(form["fields"][name]["value"], "")
                self.assertEqual([key for key, _ in form["fields"][name]["choices"]], ["", "true", "false"])

    def test_registration_ignores_groups_without_a_volunteering_yes(self):
        group = ChurchGroup.objects.create(church=self.church, name="Tehama")
        response = self.client.post(reverse("web_member_registration_create"), {
            "full_name": "Quiet Applicant", "phone_country_code": "255", "phone_number": "700200010",
            "username": "quiet-applicant", "password": "synthetic-Pass-2026",
            "password_confirmation": "synthetic-Pass-2026", "church_groups": [group.pk],
        })
        self.assertEqual(response.status_code, 201)
        self.assertFalse(Member.objects.get(user__username="quiet-applicant").church_groups.exists())

    def test_saved_volunteer_answer_is_shown_to_staff(self):
        Member.objects.filter(pk=self.member.pk).update(volunteer_interest=True)
        self.client.force_login(self.admin)
        form = self.client.get(reverse("web-api-v1:member_edit_options", args=[self.member.pk])).json()
        self.assertEqual(form["fields"]["volunteer_interest"]["value"], "true")
        profile = self.client.get(reverse("web-api-v1:member_profile", args=[self.member.pk])).json()
        self.assertIs(profile["profile"]["volunteer_interest"], True)

    def test_registration_offers_and_saves_active_groups(self):
        group = ChurchGroup.objects.create(church=self.church, name="Tehama")
        ChurchGroup.objects.create(church=self.church, name="Closed", is_active=False)
        page = self.client.get(reverse("member_registration"))
        self.assertEqual(
            page.context["registration_data"]["groups"], {str(self.church.pk): [[str(group.pk), "Tehama"]]},
        )
        response = self.client.post(reverse("web_member_registration_create"), {
            "full_name": "New Applicant", "phone_country_code": "255", "phone_number": "700200009",
            "username": "new-applicant", "password": "synthetic-Pass-2026",
            "password_confirmation": "synthetic-Pass-2026", "church_groups": [group.pk],
            "volunteer_interest": "true",
        })
        self.assertEqual(response.status_code, 201)
        applicant = Member.objects.get(user__username="new-applicant")
        self.assertQuerySetEqual(applicant.church_groups.all(), [group])
        self.assertEqual(applicant.approval_status, "PENDING")


class MergeVolunteerGroupsTests(TransactionTestCase):
    def test_volunteer_choices_become_church_groups(self):
        executor = MigrationExecutor(connection)
        self.addCleanup(lambda: MigrationExecutor(connection).migrate(executor.loader.graph.leaf_nodes()))
        before = ("members", "0010_member_volunteer_groups")
        executor.migrate([before])
        others = [node for node in executor.loader.graph.leaf_nodes() if node[0] != "members"]
        apps = executor.loader.project_state([*others, before]).apps
        church = apps.get_model("churches", "Church").objects.create(church_code="MIG-1", church_name="Merge Church")
        user = apps.get_model("users", "User").objects.create(username="merge", profile_picture="", phone_number="255700200020", church=church)
        member = apps.get_model("members", "Member").objects.create(user=user, church=church, bahasha_number="MIG-1")
        group = apps.get_model("churches", "ChurchGroup")
        member.church_groups.add(group.objects.create(church=church, name="Tehama"))
        member.volunteer_groups.add(group.objects.create(church=church, name="Vijana"))
        MigrationExecutor(connection).migrate([("members", "0011_merge_volunteer_groups")])
        names = ChurchGroup.objects.filter(members=member.pk).values_list("name", flat=True)
        self.assertCountEqual(names, ["Tehama", "Vijana"])


class OwnDetailsTests(MemberDetailsTestCase):
    url = "web-api-v1:member_own_details"

    def submit(self, payload):
        return self.client.post(reverse(self.url), payload, content_type="application/json")

    def test_member_updates_only_their_permitted_details(self):
        self.client.force_login(self.member.user)
        response = self.submit({
            "education": "Diploma", "residence_area": "Sinza", "bahasha_number": "CLAIMED", "approval_status": "REJECTED",
        })
        self.assertEqual(response.status_code, 200)
        self.member.refresh_from_db()
        self.assertEqual((self.member.education, self.member.residence_area), ("Diploma", "Sinza"))
        self.assertEqual((self.member.bahasha_number, self.member.approval_status), ("DET-1", "APPROVED"))
        self.assertTrue(AuditLog.objects.filter(user=self.member.user, action="PROFILE_UPDATED").exists())

    def test_overlong_details_are_rejected(self):
        self.client.force_login(self.member.user)
        response = self.submit({"education": "x" * 121})
        self.assertEqual(response.status_code, 422)
        self.assertIn("education", response.json()["errors"])

    def test_details_exist_only_for_accounts_with_a_member_record(self):
        profile = reverse("web-api-v1:account_profile")
        self.client.force_login(self.admin)
        self.assertIsNone(self.client.get(profile).json()["details_url"])
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 404)
        self.client.force_login(self.member.user)
        self.assertEqual(self.client.get(profile).json()["details_url"], reverse(self.url))
        self.client.logout()
        self.assertEqual(self.client.get(reverse(self.url)).status_code, 401)


class MemberEmailTests(MemberDetailsTestCase):
    url = "web-api-v1:account_profile_update"

    def setUp(self):
        super().setUp()
        self.user = self.member.user
        self.user.set_password("Synthetic-Pass-2026")
        self.user.save()
        self.client.force_login(self.user)

    def save(self, **changes):
        return self.client.post(reverse(self.url), {
            "full_name": "Details Member", "phone_country_code": "255", "phone_number": "700200002", **changes,
        })

    def test_email_change_needs_the_current_password_and_is_audited(self):
        for password, message in (("", "Enter your current password to change your email."),
                                  ("wrong", "Your current password is incorrect.")):
            refused = self.save(email="new@example.com", current_password=password)
            self.assertEqual(refused.json()["errors"], {"current_password": [message]})
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "")
        self.assertEqual(self.save(email="new@example.com", current_password="Synthetic-Pass-2026").status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "new@example.com")
        self.assertEqual(AuditLog.objects.filter(description__contains="changed the email").count(), 1)

    def test_other_changes_keep_the_email_without_a_password(self):
        User.objects.filter(pk=self.user.pk).update(email="kept@example.com")
        self.assertEqual(self.save().status_code, 200)
        self.assertEqual(self.save(email="kept@example.com").status_code, 200)
        self.user.refresh_from_db()
        self.assertEqual(self.user.email, "kept@example.com")

    def test_accounts_without_a_membership_cannot_change_their_email(self):
        self.client.force_login(self.admin)
        fields = self.client.get(reverse("web-api-v1:account_profile")).json()["fields"]
        self.assertNotIn("email", fields)
        self.assertEqual(self.save(phone_number="700200001", email="staff@example.com").status_code, 200)
        self.admin.refresh_from_db()
        self.assertEqual(self.admin.email, "")


class StaffUsernameTests(MemberDetailsTestCase):
    def test_new_names_cannot_differ_only_by_capitals(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("web-api-v1:account_create"), {
            "username": "Details-Member", "full_name": "Copy", "phone_country_code": "255",
            "phone_number": "700200009", "role": ["MEMBER"],
        }, content_type="application/json")
        self.assertEqual(response.json()["errors"]["username"], ["Username already exists."])
