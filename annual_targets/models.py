import uuid

from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from members.models import Member
from churches.models import Church
from financial_years.models import FinancialYear
from categories.models import ContributionCategory


class MemberAnnualTarget(models.Model):
    """Member contribution target and calculated progress for one year/category."""

    public_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    member = models.ForeignKey(
        Member,
        on_delete=models.CASCADE,
        related_name="annual_targets"
    )

    church = models.ForeignKey(
        Church,
        on_delete=models.CASCADE,
        related_name="annual_targets"
    )

    financial_year = models.ForeignKey(
        FinancialYear,
        on_delete=models.CASCADE,
        related_name="annual_targets"
    )

    category = models.ForeignKey(
        ContributionCategory,
        on_delete=models.CASCADE,
        related_name="annual_targets"
    )

    target_amount = models.DecimalField(
        max_digits=15,
        decimal_places=2
    )

    opening_amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0,
        validators=[MinValueValidator(0)],
        help_text="Amount received before contributions were recorded in Bahasha.",
    )

    contributed_amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )

    remaining_amount = models.DecimalField(
        max_digits=15,
        decimal_places=2,
        default=0
    )

    completion_percentage = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=0
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Member Annual Target"
        verbose_name_plural = "Member Annual Targets"
        unique_together = (
            "member",
            "financial_year",
            "category",
        )
        ordering = ["member__user__full_name", "category__name"]

    def clean(self):
        """Validate church ownership and non-negative target amounts."""

        super().clean()
        errors = {}
        if self.member_id and self.church_id and self.member.church_id != self.church_id:
            errors["member"] = "Member must belong to the selected church."
        if (
            self.financial_year_id
            and self.church_id
            and self.financial_year.church_id != self.church_id
        ):
            errors["financial_year"] = "Financial year must belong to the selected church."
        if (
            self.category_id
            and self.church_id
            and self.category.church_id != self.church_id
        ):
            errors["category"] = "Contribution category must belong to the selected church."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        """Validate the target before every persistence operation."""

        self.remaining_amount = self.target_amount - self.contributed_amount

        if self.target_amount > 0:
            self.completion_percentage = (
                self.contributed_amount / self.target_amount
            ) * 100
        else:
            self.completion_percentage = 0

        super().save(*args, **kwargs)

    def __str__(self):
        """Return a concise member, year, and category label."""

        return (
            f"{self.member.user.full_name} - "
            f"{self.category.name} - "
            f"{self.financial_year.year}"
        )
