from django.shortcuts import render
from django.urls import reverse


def configuration_screen(request, kind, endpoint, submit=None, pk=None):
    """Mount a React configuration directory or editor with its API URLs."""
    args = [] if pk is None else [pk]
    return render(request, "staff/configuration.html", {
        "kind": kind,
        "endpoint": reverse(f"web-api-v1:{endpoint}", args=args),
        "submit": reverse(f"web-api-v1:{submit}", args=args) if submit else "",
    })
