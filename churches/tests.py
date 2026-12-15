from django.test import TestCase
from django.urls import reverse

from users.models import User

from .forms import ChurchGroupForm
from .models import Church, ChurchGroup


class ChurchGroupTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(
            church_code="GROUP-001",
            church_name="Group Test Church",
        )
        self.other_church = Church.objects.create(
            church_code="GROUP-002",
            church_name="Other Group Church",
        )
        self.admin = User.objects.create_user(
            username="group-admin",
            password="Strong-Test-Password-2026",
            full_name="Group Administrator",
            phone_number="255700200001",
            role="ADMIN",
            church=self.church,
        )
        self.group = ChurchGroup.objects.create(church=self.church, name="Choir")
        self.other_group = ChurchGroup.objects.create(
            church=self.other_church,
            name="ICT",
        )
        self.client.force_login(self.admin)

    def test_group_list_is_scoped_to_administrators_church(self):
        response = self.client.get(reverse("web_church_groups"))

        self.assertContains(response, self.group.name)
        self.assertNotContains(response, self.other_group.name)

    def test_group_list_filters_by_search_type_and_status(self):
        self.group.kind = ChurchGroup.Kind.CHOIR
        self.group.save()
        ChurchGroup.objects.create(
            church=self.church, name="Retired Choir", kind=ChurchGroup.Kind.CHOIR,
            is_active=False,
        )
        ChurchGroup.objects.create(church=self.church, name="Other Choir")
        response = self.client.get(
            reverse("web_church_groups"), {"q": "choir", "kind": "CHOIR", "status": "active"},
        )
        self.assertEqual(list(response.context["church_groups"]), [self.group])

    def test_edit_cannot_move_group_to_another_church(self):
        form = ChurchGroupForm(
            {"church": self.other_church.pk, "name": "Choir", "kind": "CHOIR", "is_active": True},
            instance=self.group, request_user=self.admin,
        )
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().church_id, self.church.pk)

    def test_group_form_rejects_case_insensitive_duplicate_name(self):
        form = ChurchGroupForm(
            {
                "church": self.church.id,
                "name": "choir",
                "kind": "CHOIR",
                "description": "Duplicate",
                "is_active": True,
            },
            request_user=self.admin,
        )

        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)

    def test_group_form_ignores_submitted_church_override(self):
        form = ChurchGroupForm(
            {
                "church": self.other_church.id,
                "name": "Youth",
                "kind": ChurchGroup.Kind.MINISTRY,
                "description": "",
                "is_active": True,
            },
            request_user=self.admin,
        )

        self.assertTrue(form.fields["church"].disabled)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().church, self.church)
