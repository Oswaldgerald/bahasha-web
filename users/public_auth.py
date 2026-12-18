from django.shortcuts import render
from django.urls import reverse


def public_auth_screen(request, mode, submit_url=""):
    """Mount the public React status or recovery screen with safe route URLs."""
    return render(request, "users/public_auth.html", {
        "mode": mode, "submit_url": submit_url, "login_url": reverse("login"),
        "request_url": reverse("password_reset"),
    })
