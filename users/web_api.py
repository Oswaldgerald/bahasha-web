from typing import Literal
from smtplib import SMTPException

from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.forms import PasswordChangeForm, PasswordResetForm
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.urls import reverse
from django.views.decorators.csrf import csrf_protect
from django.views.decorators.debug import sensitive_variables
from ninja import Router, Schema
from ninja.errors import HttpError

from audit_logs.services import create_audit_log
from members.web_details import own_details_url
from users.account_services import (
    TargetedPasswordResetForm, deliver_password_reset, save_own_profile, user_queryset_for_user,
)
from users.account_setup import can_set_up_account, send_account_setup
from users.forms import ProfileUpdateForm, UserCreateForm, UserForm
from users.models import User
from users.rate_limits import throttle_response
from users.recovery import RecoveryConfirmSubmission, SetupConfirmSubmission
from web.access import CHURCH_ADMIN_ROLES
from web.form_specs import FieldSpec, error_payload, form_spec
from web.pagination import paginate_queryset

router = Router(tags=["Users and Accounts"])


class Error(Schema):
    """An account request rejected by the server."""

    detail: str


class Errors(Schema):
    """Account form validation errors grouped by field."""

    errors: dict[str, list[str]]


class Saved(Schema):
    """Navigation target following a successful account update."""

    redirect: str


class AccountFields(Schema):
    """Editable account details, excluding any existing password."""

    username: str = ""
    full_name: str = ""
    email: str | None = None
    phone_country_code: str = ""
    phone_number: str = ""
    church: int | None = None
    role: list[str] = []
    is_active: bool = False


class NewAccount(AccountFields):
    """Details and password confirmation for a new account."""

    password1: str = ""
    password2: str = ""


class PasswordInput(Schema):
    """Password-change fields for the current account."""

    old_password: str = ""
    new_password1: str = ""
    new_password2: str = ""


class RecoveryRequest(Schema):
    """An email address for a public password reset request."""

    email: str = ""


class AccountAction(Schema):
    """A supported administrative account action."""

    action: Literal["activate", "deactivate", "reset", "setup"]


class ActionResult(Schema):
    """A confirmation message for the completed account action."""

    message: str


class AccountRow(Schema):
    """Account directory fields and authorized action links."""

    id: int
    name: str
    username: str
    phone: str
    email: str
    church: str | None
    roles: list[str]
    active: bool
    is_self: bool
    reset_available: bool
    setup_available: bool
    password_pending: bool
    edit_url: str
    action_url: str


class Accounts(Schema):
    """One account directory page with workspace totals."""

    items: list[AccountRow]
    summary: dict[str, int]
    roles: list[tuple[str, str]]
    create_url: str
    page: int
    pages: int
    start: int
    end: int
    count: int


class Editor(Schema):
    """Server-defined account fields for React forms."""

    fields: dict[str, FieldSpec]
    cancel_url: str


class Profile(Editor):
    """Personal details and private photo link for the signed-in account."""

    name: str
    username: str
    church: str | None
    roles: list[str]
    picture_url: str | None
    change_url: str
    details_url: str | None


READ_ERRORS = {401: Error, 403: Error, 404: Error}
WRITE_ERRORS = {**READ_ERRORS, 409: Error, 422: Errors}
PHOTO_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "properties": {
        "full_name": {"type": "string"}, "phone_country_code": {"type": "string"},
        "phone_number": {"type": "string"}, "remove_picture": {"type": "string"},
        "email": {"type": "string"}, "current_password": {"type": "string"},
        "profile_picture": {"type": "string", "format": "binary"},
    },
}}}}}


def require_account_admin(actor):
    """Apply the same administrator rule as the Users & Roles pages."""
    if not (actor.is_superuser or actor.system_roles & CHURCH_ADMIN_ROLES):
        raise HttpError(403, "You do not have permission to manage accounts.")


def managed_account(actor, pk, *, lock=False):
    """Resolve an account inside the current workspace and protection rules."""
    require_account_admin(actor)
    queryset = user_queryset_for_user(actor)
    if lock:
        queryset = queryset.select_for_update(of=("self",))
    account = queryset.filter(pk=pk).first()
    if account is None:
        raise HttpError(404, "Account not found.")
    return account


def serialize_editor(form, cancel):
    """Serialize the server's field options and current values."""
    return {"fields": {name: form_spec(form, name, field) for name, field in form.fields.items()},
            "cancel_url": reverse(cancel)}


def account_form(actor, account=None, payload=None):
    """Use existing Django form rules and preserve self-availability."""
    kwargs = {"request_user": actor}
    if account is None:
        return UserCreateForm(payload, **kwargs)
    if payload is not None:
        payload = dict(payload)
        if payload.get("email") is None:
            payload["email"] = account.email
    form = UserForm(payload, instance=account, **kwargs)
    if not actor.is_superuser:
        form.fields["email"].disabled = True
    if account.pk == actor.pk:
        form.fields["is_active"].disabled = True
    return form


def save_account(form, creating):
    """Save a validated user or report a concurrent uniqueness conflict."""
    if not form.is_valid():
        return 422, error_payload(form)
    try:
        with transaction.atomic():
            form.save()
    except IntegrityError:
        return 409, {"detail": "An account with those details already exists."}
    return (201 if creating else 200), {"redirect": reverse("web_users")}


@router.get("/users/", response={200: Accounts, **READ_ERRORS})
def account_directory(request, q: str = "", role: str = "", account_status: str = "", page: str = "1"):
    """List visible user accounts with pagination and role/state filters."""
    actor = request.user
    require_account_admin(actor)
    users = user_queryset_for_user(actor).select_related("member_profile__church")
    summary = users.aggregate(
        total=Count("pk"), active=Count("pk", filter=Q(is_active=True)),
        administrators=Count("pk", filter=User.with_system_role("ADMIN")),
        members=Count("pk", filter=User.with_system_role("MEMBER")),
    )
    if q := q.strip()[:120]:
        users = users.filter(Q(full_name__icontains=q) | Q(username__icontains=q)
                             | Q(phone_number__icontains=q) | Q(email__icontains=q))
    if role in dict(User.ROLE_CHOICES):
        users = users.filter(User.with_system_role(role))
    if account_status in {"active", "inactive"}:
        users = users.filter(is_active=account_status == "active")
    result = paginate_queryset(request, users)
    return {
        "summary": summary, "roles": User.ROLE_CHOICES, "create_url": reverse("web_user_create"),
        "page": result.number, "pages": result.paginator.num_pages, "start": result.start_index(),
        "end": result.end_index(), "count": result.paginator.count,
        "items": [{
            "id": account.pk, "name": account.full_name or account.username, "username": account.username,
            "phone": account.phone_number, "email": account.email, "roles": account.system_role_labels,
            "church": account.church.church_name if account.church else None, "active": account.is_active,
            "is_self": account.pk == actor.pk,
            "reset_available": bool(account.email and account.is_active and account.has_usable_password()),
            "setup_available": can_set_up_account(account),
            "password_pending": not account.has_usable_password(),
            "edit_url": reverse("web_user_edit", args=[account.pk]),
            "action_url": reverse("web-api-v1:account_action", args=[account.pk]),
        } for account in result],
    }


@router.get("/users/form/", response={200: Editor, **READ_ERRORS})
def account_create_form(request):
    """Provide Add User options to authorized staff."""
    require_account_admin(request.user)
    return serialize_editor(account_form(request.user), "web_users")


@router.get("/users/{int:pk}/form/", response={200: Editor, **READ_ERRORS})
def account_update_form(request, pk: int):
    """Provide scoped Edit User values without password fields."""
    return serialize_editor(account_form(request.user, managed_account(request.user, pk)), "web_users")


@router.post("/users/", response={201: Saved, **WRITE_ERRORS})
@sensitive_variables("payload")
def account_create(request, payload: NewAccount):
    """Validate and create a new linked sign-in identity."""
    require_account_admin(request.user)
    return save_account(account_form(request.user, payload=payload.model_dump()), True)


@router.post("/users/{int:pk}/", response={200: Saved, **WRITE_ERRORS})
@transaction.atomic
def account_update(request, pk: int, payload: AccountFields):
    """Update an authorized user while preserving their password."""
    account = managed_account(request.user, pk, lock=True)
    return save_account(account_form(request.user, account, payload.model_dump()), False)


def perform_account_action(request, account, action):
    """Perform an authorized account state transition or send a targeted reset."""
    name = account.full_name or account.username
    if action == "setup":
        if not can_set_up_account(account):
            raise HttpError(409, "Setup requires an active, approved member with an email address and no password.")
        try:
            sent = send_account_setup(request, account)
        except (SMTPException, OSError) as exc:
            raise HttpError(503, "The setup email could not be sent. Check email delivery and try again.") from exc
        if not sent:
            raise HttpError(503, "The setup email was not delivered to the mail backend.")
        create_audit_log(user=request.user, church=account.church, action="OTHER",
                         description=f"Sent a first-password setup link to {name}.",
                         entity_type="User", entity_id=account.pk, request=request)
        return f"Setup link sent to {name}."
    if action == "reset":
        if not account.email or not account.is_active or not account.has_usable_password():
            raise HttpError(409, "Password reset requires an active account with an email address and a usable password.")
        form = TargetedPasswordResetForm(account)
        if not form.is_valid():
            raise HttpError(409, "The account email address is not valid.")
        deliver_password_reset(request, form)
        create_audit_log(user=request.user, church=account.church, action="PASSWORD_RESET",
                         description=f"Requested a password reset link for {name}.",
                         entity_type="User", entity_id=account.pk, request=request)
        return f"Password reset link requested for {name}."
    if action == "deactivate" and account.pk == request.user.pk:
        raise HttpError(409, "You cannot deactivate your own account.")
    account.is_active = action == "activate"
    account.save(update_fields=["is_active", "updated_at"])
    return f"{name} {'activated' if account.is_active else 'deactivated'}."


@router.post("/users/{int:pk}/action/", response={200: ActionResult, 429: Error, 503: Error, **WRITE_ERRORS})
def account_action(request, pk: int, payload: AccountAction):
    """Apply the requested action only to a visible account."""
    account = managed_account(request.user, pk)
    if payload.action in {"reset", "setup"} and (limited := throttle_response(request, "staff_mail", str(account.pk))):
        return limited
    return {"message": perform_account_action(request, account, payload.action)}


@router.get("/profile/", response={200: Profile, 401: Error})
def account_profile(request):
    """Expose only the signed-in user's own profile."""
    user = request.user
    return {
        **serialize_editor(ProfileUpdateForm(instance=user), "web_profile"),
        "name": user.full_name or user.username, "username": user.username,
        "church": user.church.church_name if user.church else None, "roles": user.system_role_labels,
        "picture_url": reverse("web_profile_picture") if user.profile_picture else None,
        "change_url": reverse("web_change_password"), "details_url": own_details_url(user),
    }


@router.post("/profile/", response={200: Saved, **WRITE_ERRORS}, openapi_extra=PHOTO_BODY)
def account_profile_update(request):
    """Validate and save the current user's profile or photo."""
    form = ProfileUpdateForm(request.POST, request.FILES, instance=request.user)
    if not form.is_valid():
        return 422, error_payload(form)
    try:
        save_own_profile(request, form)
    except IntegrityError:
        return 409, {"detail": "The phone number is already in use."}
    return {"redirect": reverse("web_profile")}


@router.get("/password/", response={200: Editor, 401: Error})
def account_password_form(request):
    """Return the signed-in password change fields."""
    return serialize_editor(PasswordChangeForm(request.user), "web_profile")


@router.post("/password/", response={200: Saved, **WRITE_ERRORS})
@sensitive_variables("payload", "form")
def account_password_change(request, payload: PasswordInput):
    """Change the password without ending the current browser session."""
    form = PasswordChangeForm(request.user, payload.model_dump())
    if not form.is_valid():
        return 422, error_payload(form)
    update_session_auth_hash(request, form.save())
    return {"redirect": reverse("web_profile")}


@router.post("/recovery/", auth=None, response={200: Saved, 422: Errors, 429: Error, 503: Error})
@csrf_protect
def account_recovery_request(request, payload: RecoveryRequest):
    """Request a reset email without disclosing account existence."""
    if limited := throttle_response(request, "recovery", payload.email):
        return limited
    form = PasswordResetForm(payload.model_dump())
    if not form.is_valid():
        return 422, error_payload(form)
    deliver_password_reset(request, form)
    return {"redirect": reverse("password_reset_done")}


RESET_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["new_password1", "new_password2"],
    "properties": {"new_password1": {"type": "string"}, "new_password2": {"type": "string"}},
}}}}}


@router.post("/recovery/{uidb64}/confirm/", auth=None, response={200: Saved, 409: Error, 422: Errors, 429: Error, 503: Error}, openapi_extra=RESET_BODY)
@csrf_protect
def account_recovery_confirm(request, uidb64: str):
    """Complete a reset only after the email link was opened in this session."""
    if limited := throttle_response(request, "recovery_confirm"):
        return limited
    return RecoveryConfirmSubmission.as_view()(request, uidb64=uidb64, token=RecoveryConfirmSubmission.reset_url_token)


@router.post("/setup/{uidb64}/confirm/", auth=None, response={200: Saved, 409: Error, 422: Errors, 429: Error, 503: Error}, openapi_extra=RESET_BODY)
@csrf_protect
@transaction.atomic
def account_setup_submit(request, uidb64: str):
    """Set a first password only from an eligible browser-bound invitation."""
    if limited := throttle_response(request, "setup_confirm"):
        return limited
    return SetupConfirmSubmission.as_view()(request, uidb64=uidb64, token=SetupConfirmSubmission.reset_url_token)
