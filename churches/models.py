import uuid

from django.db import models


class Church(models.Model):
    """Top-level congregation that owns all operational and financial data."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    church_code = models.CharField(max_length=50, unique=True)
    church_name = models.CharField(max_length=255)
    parish = models.CharField(max_length=255, blank=True, null=True)
    district = models.CharField(max_length=255, blank=True, null=True)
    location = models.CharField(max_length=255, blank=True, null=True)

    is_active = models.BooleanField(default=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Church"
        verbose_name_plural = "Churches"
        ordering = ["church_name"]

    def __str__(self):
        """Return the church name used throughout forms and administration."""

        return f"{self.church_name} ({self.church_code})"


class ChurchGroup(models.Model):
    """Configurable ministry or service group belonging to one church."""

    class Kind(models.TextChoices):
        """Group types used in the directory and membership picker."""

        CHOIR = "CHOIR", "Choir / Kwaya"
        FELLOWSHIP = "FELLOWSHIP", "Fellowship / Umoja"
        MINISTRY = "MINISTRY", "Ministry / Huduma"
        SERVICE_TEAM = "SERVICE_TEAM", "Service Team / Timu ya huduma"
        OTHER = "OTHER", "Other / Nyingine"

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    church = models.ForeignKey(
        Church,
        on_delete=models.CASCADE,
        related_name="church_groups",
    )
    name = models.CharField(max_length=120)
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["church", "name"],
                name="unique_church_group_name",
            )
        ]

    def __str__(self):
        """Return the group and church names as a scoped display label."""

        return f"{self.name} - {self.church.church_name}"
