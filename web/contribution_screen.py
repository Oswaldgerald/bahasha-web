from django.shortcuts import render
from django.urls import reverse

SCREENS = {
    "records": ("contribution_records", None),
    "manual": ("contribution_create_form", "contribution_create"),
    "edit": ("contribution_edit_form", "contribution_update"),
    "upload": ("upload_form", "upload_validate"),
    "uploads": ("upload_history", None),
    "detail": ("upload_detail", None),
}


def contribution_screen(request, mode, pk=None):
    """Mount the unified workspace with its scoped API links."""
    if mode not in SCREENS or pk is None and mode in {"edit", "detail"}:
        mode = "records"
    read, write = SCREENS[mode]
    args = [] if pk is None else [pk]
    return render(request, "staff/contributions.html", {
        "mode": mode, "endpoint": reverse(f"web-api-v1:{read}", args=args),
        "submit": reverse(f"web-api-v1:{write}", args=args) if write else "",
    })
