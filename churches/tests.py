from django.test import Client, TestCase
from django.urls import reverse

from jumuiya.models import Jumuiya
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
        response = self.client.get(reverse("web-api-v1:configuration_groups"))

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
            reverse("web-api-v1:configuration_groups"), {"q": "choir", "kind": "CHOIR", "status": "active"},
        )
        self.assertEqual([item["id"] for item in response.json()["items"]], [self.group.pk])

    def test_staff_can_only_update_their_church(self):
        directory = reverse("web-api-v1:configuration_churches")
        host = self.client.get(reverse("web_churches"))
        self.assertContains(host, directory)
        data = self.client.get(directory).json()
        self.assertEqual([item["id"] for item in data["items"]], [self.church.pk])
        self.assertIsNone(data["workspace"])
        self.assertIsNone(data["create_url"])
        payload = {"church_name": "Updated Church", "church_code": self.church.church_code}
        self.assertEqual(self.client.post(directory, payload, content_type="application/json").status_code, 403)
        for church, expected in ((self.other_church, 404), (self.church, 200)):
            url = reverse("web-api-v1:configuration_church_update", args=[church.pk])
            self.assertEqual(self.client.post(url, payload, content_type="application/json").status_code, expected)
        self.church.refresh_from_db()
        self.assertEqual(self.church.church_name, "Updated Church")

    def test_workspace_api_requires_superuser_csrf_and_active_church(self):
        endpoint = reverse("web-api-v1:configuration_workspace")
        payload = {"church": self.other_church.pk}
        self.assertEqual(self.client.post(endpoint, payload, content_type="application/json").status_code, 403)
        self.admin.is_superuser = True
        self.admin.save(update_fields=["is_superuser"])
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(endpoint, payload, content_type="application/json").status_code, 403)
        self.assertEqual(client.get(reverse("web_churches")).status_code, 200)
        headers = {"X-CSRFToken": client.cookies["csrftoken"].value}
        response = client.post(endpoint, payload, content_type="application/json", headers=headers)
        self.assertEqual(response.status_code, 200, response.content)
        picker = client.get(reverse("web-api-v1:configuration_churches")).json()["workspace"]
        self.assertEqual(picker["field"]["value"], str(self.other_church.pk))
        for name in ("configuration_group_form", "configuration_jumuiya_form", "member_create_options"):
            field = client.get(reverse(f"web-api-v1:{name}")).json()["fields"]["church"]
            self.assertEqual(field["value"], str(self.other_church.pk))
            self.assertTrue(field["disabled"])
        self.assertEqual(client.post(endpoint, {"church": None}, content_type="application/json", headers=headers).status_code, 200)
        self.assertNotIn("workspace_church_id", client.session)
        self.other_church.is_active = False
        self.other_church.save(update_fields=["is_active"])
        self.assertEqual(client.post(endpoint, payload, content_type="application/json", headers=headers).status_code, 422)

    def test_group_and_jumuiya_writes_enforce_scoping_and_validate_duplicates(self):
        for kind, model, extra in (
            ("group", ChurchGroup, {"kind": "MINISTRY"}),
            ("jumuiya", Jumuiya, {"leader_name": "Community Leader"}),
        ):
            with self.subTest(kind=kind):
                create = reverse(f"web-api-v1:configuration_{kind}_create")
                payload = {"name": "Youth", "church": self.other_church.pk, **extra}
                response = self.client.post(create, payload, content_type="application/json")
                self.assertEqual(response.status_code, 201, response.content)
                record = model.objects.get(name="Youth")
                self.assertEqual(record.church_id, self.church.pk)
                duplicate = self.client.post(create, payload, content_type="application/json")
                self.assertEqual(duplicate.status_code, 422)
                foreign = model.objects.create(name="Foreign", church=self.other_church)
                for action in ("edit_form", "update"):
                    url = reverse(f"web-api-v1:configuration_{kind}_{action}", args=[foreign.pk])
                    response = self.client.get(url) if action == "edit_form" else self.client.post(
                        url, payload, content_type="application/json",
                    )
                    self.assertEqual(response.status_code, 404)
                update = reverse(f"web-api-v1:configuration_{kind}_update", args=[record.pk])
                response = self.client.post(
                    update, {**payload, "name": "Renamed", "is_active": False},
                    content_type="application/json",
                )
                self.assertEqual(response.status_code, 200, response.content)
                record.refresh_from_db()
                self.assertEqual(record.church_id, self.church.pk)
                self.assertFalse(record.is_active)

    def test_configuration_roles_and_directory_pagination(self):
        urls = [reverse(f"web-api-v1:configuration_{name}") for name in ("churches", "groups", "jumuiya")]
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 401)
        self.admin.role = "ASSISTANT_PASTOR"
        self.admin.save(update_fields=["role"])
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(urls[0]).status_code, 403)
        self.assertEqual(self.client.get(urls[1]).status_code, 200)
        Jumuiya.objects.bulk_create([
            Jumuiya(church=self.church, name=f"Community {i:02}", leader_name="Sample Leader")
            for i in range(21)
        ])
        result = self.client.get(urls[2], {"q": "sample leader", "page": 2}).json()
        self.assertEqual((result["count"], result["page"], len(result["items"])), (21, 2, 1))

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
