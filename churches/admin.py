from django.contrib import admin

from config.admin_mixins import RowDeleteActionMixin

from .models import Church, ChurchGroup


@admin.register(Church)
class ChurchAdmin(RowDeleteActionMixin, admin.ModelAdmin):
    """Configure church search, filters, editing, and row actions."""

    list_display = (
        "church_name",
        "church_code",
        "parish",
        "district",
        "location",
        "is_active",
        "created_at",
    )
    search_fields = (
        "church_name",
        "church_code",
        "parish",
        "district",
    )
    list_filter = (
        "is_active",
        "district",
        "parish",
    )
    readonly_fields = (
        "created_at",
        "updated_at",
    )


@admin.register(ChurchGroup)
class ChurchGroupAdmin(RowDeleteActionMixin, admin.ModelAdmin):
    """Configure church-group administration and ownership filters."""

    list_display = ("name", "kind", "church", "is_active", "created_at")
    list_filter = ("church", "kind", "is_active")
    search_fields = ("name", "church__church_name")
    readonly_fields = ("created_at", "updated_at")
