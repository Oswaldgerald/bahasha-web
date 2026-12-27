"""Mobile endpoint that lets a signed-in member change their password."""

from django.contrib.auth.forms import PasswordChangeForm
from django.db import transaction
from django.views.decorators.debug import sensitive_variables
from ninja import Router, Schema

from api.common.errors import ApiError
from api.common.schemas import ErrorSchema
from audit_logs.services import create_audit_log
from users.api.auth import member_bearer
from users.api.schemas import TokenResponseSchema
from users.models import User
from users.rate_limits import throttle_response
from users.tokens import issue_token_pair, token_response

router = Router(tags=["authentication"])
API_FIELDS = {
    "old_password": "current_password",
    "new_password1": "new_password",
    "new_password2": "new_password",
}


class PasswordChangeSchema(Schema):
    """Prove knowledge of the current password before replacing it."""

    current_password: str
    new_password: str


def enforce_password_limit(request):
    """Stop a stolen session from being used to guess the current password."""
    limited = throttle_response(request, "password_change", str(request.auth.user.pk))
    if limited is None:
        return
    if limited.status_code == 429:
        raise ApiError("RATE_LIMITED", "Too many attempts. Please wait before trying again.", status=429)
    raise ApiError("SERVICE_UNAVAILABLE", "This service is temporarily unavailable. Try again shortly.", status=503)


def password_errors(form):
    """Group the form's errors under the names used by the mobile API."""
    fields = {}
    for name, messages in form.errors.items():
        fields.setdefault(API_FIELDS.get(name, name), []).extend(messages)
    return fields


@router.post(
    "/password/change",
    auth=member_bearer,
    response={
        200: TokenResponseSchema, 401: ErrorSchema, 403: ErrorSchema,
        422: ErrorSchema, 429: ErrorSchema, 503: ErrorSchema,
    },
)
@sensitive_variables("payload", "form")
def change_password(request, payload: PasswordChangeSchema):
    """Change the password, end every mobile session, and renew this device's."""
    enforce_password_limit(request)
    member = request.auth.member
    with transaction.atomic():
        user = User.objects.select_for_update().get(pk=request.auth.user.pk)
        form = PasswordChangeForm(user, {
            "old_password": payload.current_password,
            "new_password1": payload.new_password,
            "new_password2": payload.new_password,
        })
        if not form.is_valid():
            raise ApiError(
                "VALIDATION_ERROR",
                "The password could not be changed.",
                status=422,
                fields=password_errors(form),
            )
        # Saving a new password revokes all of the account's mobile sessions.
        form.save()
        _, access_token, refresh_token = issue_token_pair(user, request.auth.session)
        create_audit_log(
            user=user, church=member.church, action="OTHER",
            description="Member changed their password in the mobile app.",
            entity_type="User", entity_id=user.pk, request=request,
        )
    return token_response(member, access_token, refresh_token)
