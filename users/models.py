from django.contrib.auth.models import AbstractUser
from django.contrib.postgres.fields import ArrayField
from django.db import models
from pathlib import Path
import uuid

from churches.models import Church


def profile_picture_path(instance, filename):
    """Generate an unguessable per-user storage path preserving the extension."""

    extension = Path(filename).suffix.lower()
    return f"profile_pictures/user_{instance.pk}/{uuid.uuid4().hex}{extension}"


class User(AbstractUser):
    """Bahasha account with church assignment, role, phone, and profile image."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)

    ROLE_CHOICES = [
            ("MAIN_PASTOR", "Main Pastor"),
            ("ASSISTANT_PASTOR", "Assistant Pastor"),
            ("CONGREGATION_ELDER", "Congregation Elder"),
            ("ADMIN", "Administrator"),
            ("FINANCE_OFFICER", "Finance Officer"),
            ("AUDITOR", "Auditor"),
            ("MEMBER", "Member"),
    ]

    church = models.ForeignKey(
        Church,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="users"
    )

    full_name = models.CharField(max_length=255)
    phone_number = models.CharField(max_length=20, unique=True)
    role = models.CharField(max_length=30, choices=ROLE_CHOICES)
    additional_roles = ArrayField(
        models.CharField(max_length=30, choices=ROLE_CHOICES),
        default=list,
        blank=True,
    )
    profile_picture = models.ImageField(
        upload_to=profile_picture_path,
        blank=True,
    )
    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ["full_name", "phone_number", "role"]

    class Meta:
        verbose_name = "User"
        verbose_name_plural = "Users"
        ordering = ["full_name"]

    @property
    def system_roles(self):
        """Return all assigned role codes, including the legacy primary role."""
        return {self.role, *self.additional_roles} & dict(self.ROLE_CHOICES).keys()

    @property
    def system_role_labels(self):
        """Return display labels for the account's combined roles."""
        roles = self.system_roles
        return [label for code, label in self.ROLE_CHOICES if code in roles]

    @classmethod
    def with_system_role(cls, role):
        """Match a role whether it is primary or additional."""
        return models.Q(role=role) | models.Q(additional_roles__contains=[role])

    def __str__(self):
        """Return the user's name and assigned role."""

        return f"{self.full_name} - {self.role}"


class ApiTokenSession(models.Model):
    """Hashed, device-bound mobile access and refresh-token session."""

    PLATFORM_CHOICES = [
        ("android", "Android"),
        ("ios", "iOS"),
    ]

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    family_id = models.UUIDField(default=uuid.uuid4, editable=False, db_index=True)
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="api_token_sessions",
    )
    access_token_hash = models.CharField(max_length=64, unique=True)
    refresh_token_hash = models.CharField(max_length=64, unique=True)
    installation_id = models.UUIDField()
    platform = models.CharField(max_length=20, choices=PLATFORM_CHOICES)
    app_version = models.CharField(max_length=40, blank=True)
    device_name = models.CharField(max_length=120, blank=True)
    access_expires_at = models.DateTimeField()
    refresh_expires_at = models.DateTimeField()
    last_used_at = models.DateTimeField(blank=True, null=True)
    revoked_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "revoked_at"]),
            models.Index(fields=["refresh_expires_at"]),
        ]

    def __str__(self):
        """Return the account, platform, and public session identifier."""

        return f"{self.user.username} - {self.platform} - {self.public_id}"
