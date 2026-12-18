from django.contrib.auth.views import PasswordResetConfirmView
from django.http import JsonResponse
from django.urls import reverse, reverse_lazy
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET

from web.form_specs import error_payload
from users.public_auth import public_auth_screen
from users.account_setup import setup_tokens


@never_cache
@require_GET
def recovery_request(request):
    """Host the public password-reset request form."""
    return public_auth_screen(request, "request", reverse("web-api-v1:account_recovery_request"))


@never_cache
@require_GET
def recovery_sent(request):
    """Show the same confirmation regardless of account existence."""
    return public_auth_screen(request, "sent")


@never_cache
@require_GET
def recovery_complete(request):
    """Host the React password-reset completion screen."""
    return public_auth_screen(request, "complete")


class RecoveryConfirmScreen(PasswordResetConfirmView):
    """Use Django's token-to-session redirect before mounting React."""

    http_method_names = ["get", "head", "options"]
    confirm_endpoint = "web-api-v1:account_recovery_confirm"
    confirm_mode = "confirm"
    invalid_mode = "invalid"

    def render_to_response(self, context, **response_kwargs):
        """Render only the status and the token-free API URL."""
        submit_url = reverse(self.confirm_endpoint, args=[self.kwargs["uidb64"]]) if self.validlink else ""
        return public_auth_screen(self.request, self.confirm_mode if self.validlink else self.invalid_mode, submit_url)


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


class SetupConfirmScreen(RecoveryConfirmScreen):
    """Host a token-free first-password form after Django's redirect."""

    token_generator = setup_tokens
    confirm_endpoint = "web-api-v1:account_setup_submit"
    confirm_mode = "setup"
    invalid_mode = "setup-invalid"


class SetupConfirmSubmission(RecoveryConfirmSubmission):
    """Consume a first-password link without signing the member in automatically."""

    token_generator = setup_tokens
    success_url = reverse_lazy("account_setup_complete")

    def get_user(self, uidb64):
        """Lock the account while checking and consuming the setup link."""
        user = super().get_user(uidb64)
        return type(user).objects.select_for_update().filter(pk=user.pk).first() if user else None


@never_cache
@require_GET
def account_setup_complete(request):
    """Show the member that their first password is ready."""
    return public_auth_screen(request, "setup-complete")
