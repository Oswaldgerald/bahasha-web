from django.contrib import admin

from config.admin_mixins import RowDeleteActionMixin
from contributions.services import refresh_target

from .models import MemberAnnualTarget


@admin.register(MemberAnnualTarget)
class MemberAnnualTargetAdmin(RowDeleteActionMixin, admin.ModelAdmin):
    """Configure member target administration and financial filters."""

    list_display = (
        "member",
        "church",
        "financial_year",
        "category",
        "target_amount",
        "opening_amount",
        "contributed_amount",
        "remaining_amount",
        "completion_percentage",
        "updated_at",
    )

    search_fields = (
        "member__user__full_name",
        "member__bahasha_number",
        "category__name",
    )

    list_filter = (
        "church",
        "financial_year",
        "category",
    )

    readonly_fields = (
        "contributed_amount",
        "remaining_amount",
        "completion_percentage",
        "created_at",
        "updated_at",
    )

    def save_model(self, request, obj, form, change):
        """Save the target with its total derived from opening and posted amounts."""

        refresh_target(obj)
