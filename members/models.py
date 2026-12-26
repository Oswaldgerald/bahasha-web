import uuid

from django.db import models
from django.core.exceptions import ValidationError
from users.models import User
from churches.models import Church, ChurchGroup
from jumuiya.models import Jumuiya


class Member(models.Model):
    """Church membership profile linked one-to-one with a user account."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    APPROVAL_STATUS = [
        ("PENDING", "Pending"),
        ("APPROVED", "Approved"),
        ("REJECTED", "Rejected"),
    ]

    GENDER_CHOICES = [
        ("MALE", "Male"),
        ("FEMALE", "Female"),
    ]

    MARITAL_STATUS_CHOICES = [
        ("SINGLE", "Not Married"),
        ("MARRIED", "Married"),
        ("SEPARATED", "Separated"),
        ("DIVORCED", "Divorced"),
        ("WIDOWED", "Widowed"),
    ]

    user = models.OneToOneField(
        User, on_delete=models.CASCADE, related_name="member_profile"
    )

    church = models.ForeignKey(Church, on_delete=models.CASCADE, related_name="members")

    jumuiya = models.ForeignKey(
        Jumuiya,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="members",
    )

    bahasha_number = models.CharField(max_length=100, unique=True)

    gender = models.CharField(
        max_length=20, choices=GENDER_CHOICES, blank=True, null=True
    )

    marital_status = models.CharField(
        max_length=20,
        choices=MARITAL_STATUS_CHOICES,
        blank=True,
        null=True,
    )

    church_groups = models.ManyToManyField(
        ChurchGroup,
        blank=True,
        related_name="members",
    )

    demographics = models.TextField(blank=True, null=True)

    date_of_birth = models.DateField(blank=True, null=True)
    birthplace = models.CharField(max_length=120, blank=True)
    is_baptized = models.BooleanField(blank=True, null=True)
    baptism_date = models.DateField(blank=True, null=True)
    is_confirmed = models.BooleanField(blank=True, null=True)
    confirmation_date = models.DateField(blank=True, null=True)
    occupation = models.CharField(max_length=120, blank=True)
    workplace = models.CharField(max_length=120, blank=True)
    education = models.CharField(max_length=120, blank=True)
    professional_skills = models.CharField(max_length=255, blank=True)
    volunteer_interest = models.BooleanField(blank=True, null=True)
    residence_area = models.CharField(max_length=120, blank=True)
    residence_neighborhood = models.CharField(max_length=120, blank=True)
    residence_street = models.CharField(max_length=120, blank=True)
    residence_house_number = models.CharField(max_length=40, blank=True)
    residence_directions = models.CharField(max_length=255, blank=True)
    participates_online_only = models.BooleanField(default=False)

    approval_status = models.CharField(
        max_length=20, choices=APPROVAL_STATUS, default="PENDING"
    )

    approved_at = models.DateTimeField(blank=True, null=True)

    last_rejected_at = models.DateTimeField(blank=True, null=True, editable=False)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Member"
        verbose_name_plural = "Members"
        ordering = ["user__full_name"]

    def clean(self):
        """Validate linked account, church, and Jumuiya ownership."""

        super().clean()
        errors = {}

        if self.user_id and self.church_id and self.user.church_id != self.church_id:
            errors["church"] = "Member and user account must belong to the same church."

        if (
            self.jumuiya_id
            and self.church_id
            and self.jumuiya.church_id != self.church_id
        ):
            errors["jumuiya"] = "Jumuiya must belong to the selected church."

        if errors:
            raise ValidationError(errors)

    def __str__(self):
        """Return the member name and Bahasha number."""

        return f"{self.user.full_name} ({self.bahasha_number})"


class ApplicationAccessCode(models.Model):
    """Current verification code for one application and delivery channel."""

    class Channel(models.TextChoices):
        """Supported ways to deliver a pending application code."""

        OFFICE = "office", "Church office"
        EMAIL = "email", "Email"

    member = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="application_access_codes")
    channel = models.CharField(max_length=6, choices=Channel, default=Channel.OFFICE)
    digest = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("member", "channel"), name="one_application_code_per_channel"),
        ]
