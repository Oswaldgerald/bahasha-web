from django.contrib.auth.views import PasswordResetConfirmView
from django.http import JsonResponse
from django.shortcuts import render
from django.urls import reverse, reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.form_specs import error_payload


def recovery_screen(request, mode, submit_url=""):
    """Host a public React recovery screen without embedding a reset token."""
    return render(request, "users/recovery.html", {
        "mode": mode, "submit_url": submit_url, "login_url": reverse("login"),
        "request_url": reverse("password_reset"),
    })


@never_cache
@require_GET
def recovery_request(request):
    """Host the public password-reset request form."""
    return recovery_screen(request, "request", reverse("web-api-v1:account_recovery_request"))


@never_cache
@require_GET
def recovery_sent(request):
    """Show the same confirmation regardless of account existence."""
    return recovery_screen(request, "sent")


@never_cache
@require_GET
def recovery_complete(request):
    """Host the React password-reset completion screen."""
    return recovery_screen(request, "complete")


class RecoveryConfirmScreen(PasswordResetConfirmView):
    """Use Django's token-to-session redirect before mounting React."""

    http_method_names = ["get", "head", "options"]

    def render_to_response(self, context, **response_kwargs):
        """Render only the status and the token-free API URL."""
        submit_url = reverse("web-api-v1:account_recovery_confirm", args=[self.kwargs["uidb64"]])
        return recovery_screen(self.request, "confirm" if self.validlink else "invalid", submit_url if self.validlink else "")


class RecoveryConfirmSubmission(PasswordResetConfirmView):
    """Validate a reset using the same Django verification and password form."""

    success_url = reverse_lazy("password_reset_complete")

    def render_to_response(self, context, **response_kwargs):
        """Reject invalid, expired, or missing reset sessions."""
        return JsonResponse({"detail": "This reset link is invalid or expired."}, status=409)

    def form_invalid(self, form):
        """Return password validation errors without consuming the link."""
        return JsonResponse(error_payload(form), status=422)

    def form_valid(self, form):
        """Save the password and consume the reset session before redirecting."""
        super().form_valid(form)
        return JsonResponse({"redirect": str(self.success_url)})
