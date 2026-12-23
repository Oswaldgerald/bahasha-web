"""Test step checks, volunteer groups, and members' own detail updates."""

from django.test import TestCase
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


class VolunteerGroupTests(MemberDetailsTestCase):
    def setUp(self):
        super().setUp()
        self.group = ChurchGroup.objects.create(church=self.church, name="Tehama")

    def save(self, interest, group=None):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("web-api-v1:member_update", args=[self.member.pk]), {
            "username": "details-member", "full_name": "Details Member", "phone_country_code": "255",
            "phone_number": "700200002", "bahasha_number": "DET-1", "approval_status": "APPROVED",
            "is_active": "on", "volunteer_interest": interest, "volunteer_groups": [(group or self.group).pk],
        })
        return response

    def test_groups_are_kept_only_for_interested_members(self):
        self.assertEqual(self.save("true").status_code, 200)
        self.assertQuerySetEqual(self.member.volunteer_groups.all(), [self.group])
        self.assertFalse(self.member.church_groups.exists())
        profile = self.client.get(reverse("web-api-v1:member_profile", args=[self.member.pk])).json()
        self.assertEqual(profile["volunteer_groups"], ["Tehama"])
        self.assertEqual(self.save("false").status_code, 200)
        self.assertFalse(self.member.volunteer_groups.exists())

    def test_groups_from_another_church_are_rejected(self):
        other = Church.objects.create(church_code="DET-3", church_name="Another Church")
        response = self.save("true", ChurchGroup.objects.create(church=other, name="Foreign"))
        self.assertEqual(response.status_code, 422)
        self.assertIn("volunteer_groups", response.json()["errors"])

    def test_registration_offers_and_saves_active_groups(self):
        ChurchGroup.objects.create(church=self.church, name="Closed", is_active=False)
        page = self.client.get(reverse("member_registration"))
        self.assertEqual(
            page.context["registration_data"]["groups"], {str(self.church.pk): [[str(self.group.pk), "Tehama"]]},
        )
        response = self.client.post(reverse("web_member_registration_create"), {
            "full_name": "New Applicant", "phone_country_code": "255", "phone_number": "700200009",
            "username": "new-applicant", "password": "synthetic-Pass-2026",
            "password_confirmation": "synthetic-Pass-2026",
            "volunteer_interest": "true", "volunteer_groups": [self.group.pk],
        })
        self.assertEqual(response.status_code, 201)
        applicant = Member.objects.get(user__username="new-applicant")
        self.assertQuerySetEqual(applicant.volunteer_groups.all(), [self.group])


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
