from django.shortcuts import render
from django.urls import reverse


def reporting_screen(request, mode, endpoint, submit=None):
    """Mount an authorized reporting or staff activity workflow."""
    return render(request, "staff/reporting.html", {
        "mode": mode, "endpoint": reverse(f"web-api-v1:{endpoint}"),
        "submit": reverse(f"web-api-v1:{submit}") if submit else "",
    })
