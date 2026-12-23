from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.db import connection
from django.test import TestCase, TransactionTestCase

from churches.models import Church
from users.models import User

from . import bahasha_numbers
from .forms import MemberCreateForm, MemberEditForm
from .models import Member
from .services import register_member


def add_member(church, number, index):
    """Store a member directly, as numbers saved before the limit were."""
    user = User.objects.create_user(
        username=f"holder-{index}", password="Strong-Test-Password-2026", full_name=f"Holder {index}",
        phone_number=f"+25571000{index:04d}", church=church, role="MEMBER",
    )
    return Member.objects.create(user=user, church=church, bahasha_number=number)


def register(church, index):
    """Register one applicant through the public registration service."""
    return register_member({
        "username": f"applicant-{index}", "full_name": f"Applicant {index}",
        "phone_number": f"+25572000{index:04d}", "church": church,
    }, profile={})


class GeneratedNumberTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="NUM", church_name="Number Church")

    def test_numbers_continue_across_churches_and_ignore_older_formats(self):
        other = Church.objects.create(church_code="NUM-2", church_name="Second Church")
        for index, number in enumerate(["5899999999555", "REG-ABC", "B-77", "0420", "41"]):
            add_member(self.church, number, index)
        self.assertEqual(register(self.church, 1).bahasha_number, "42")
        self.assertEqual(register(other, 2).bahasha_number, "43")

    def test_gap_is_used_after_highest_number_and_full_range_is_refused(self):
        with patch.object(bahasha_numbers, "HIGHEST_NUMBER", 3):
            add_member(self.church, "1", 1)
            add_member(self.church, "3", 3)
            self.assertEqual(register(self.church, 1).bahasha_number, "2")
            with self.assertRaises(ValidationError) as context:
                register(self.church, 2)
        self.assertIn("bahasha_number", context.exception.message_dict)
        self.assertFalse(User.objects.filter(username="applicant-2").exists())

    def test_registration_retries_when_staff_take_the_number_first(self):
        add_member(self.church, "7", 7)
        with patch("members.services.next_number", side_effect=["7", "8"]):
            self.assertEqual(register(self.church, 1).bahasha_number, "8")


class StaffNumberTests(TestCase):
    def setUp(self):
        self.church = Church.objects.create(church_code="NUM", church_name="Number Church")
        self.admin = User.objects.create_user(
            username="number-admin", full_name="Number Admin", phone_number="+255730000001",
            role="ADMIN", church=self.church,
        )

    def payload(self, number):
        return {
            "username": "typed", "full_name": "Typed Member", "phone_country_code": "255",
            "phone_number": "740000001", "password": "Strong-Test-Password-2026",
            "church": self.church.pk, "bahasha_number": number, "approval_status": "APPROVED",
            "is_active": "on",
        }

    def test_new_number_must_be_short_and_numeric(self):
        for number, valid in {
            "1": True, "99999": True, "100000": False, "042": False, "B-1": False, "٤٢": False,
        }.items():
            with self.subTest(number=number):
                form = MemberCreateForm(self.payload(number), request_user=self.admin)
                self.assertEqual("bahasha_number" not in form.errors, valid)

    def test_existing_long_number_can_be_kept_but_not_replaced_by_another(self):
        member = add_member(self.church, "5899999999555", 1)
        form = MemberEditForm(self.payload("5899999999555"), member=member, request_user=self.admin)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.save().bahasha_number, "5899999999555")
        for number, valid in {"5899999999556": False, "12": True}.items():
            with self.subTest(number=number):
                form = MemberEditForm(self.payload(number), member=member, request_user=self.admin)
                self.assertEqual(form.is_valid(), valid)


class ConcurrentRegistrationTests(TransactionTestCase):
    def test_simultaneous_registrations_get_different_numbers(self):
        church = Church.objects.create(church_code="NUM", church_name="Number Church")

        def submit(index):
            try:
                return register(church, index).bahasha_number
            finally:
                connection.close()

        with ThreadPoolExecutor(max_workers=8) as pool:
            numbers = list(pool.map(submit, range(8)))
        self.assertCountEqual(numbers, [str(number) for number in range(1, 9)])
