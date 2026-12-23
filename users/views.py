import json

from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST
from ninja.errors import HttpError

from users.account_services import user_queryset_for_user
from users.models import User
from users.profile_pictures import profile_picture_response
from users.rate_limits import throttle_response
from users.web_api import perform_account_action
from web.access import STAFF_DASHBOARD_ROLES, church_admin_required

PENDING_MEMBERSHIP = (
    "Your membership is still waiting for approval. "
    "Contact your church office to have it approved, then sign in again."
)


def authenticated_home(user):
    """Choose the correct landing page for an authenticated account role."""

    if user.is_superuser or user.system_roles & STAFF_DASHBOARD_ROLES:
        return "web_dashboard"
    return "web_profile"


@never_cache
@require_GET
def login_view(request):
    """Serve the React sign-in shell and its backend configuration."""

    if request.user.is_authenticated:
        return redirect(authenticated_home(request.user))

    return render(
        request,
        "users/login.html",
        {
            "login_data": {
                "nextUrl": request.GET.get("next", ""),
                "csrfToken": get_token(request),
                "submitUrl": reverse("web_session_login"),
                "resetUrl": reverse("password_reset"),
                "registerUrl": reverse("member_registration"),
            },
        },
    )


def has_pending_membership(username, password):
    """Check whether correct credentials belong to a member awaiting approval."""
    account = User.objects.filter(
        username=username, is_active=False, member_profile__approval_status="PENDING",
    ).first()
    if account is None:
        # Hash anyway so response time does not reveal which accounts are pending.
        User().set_password(password)
        return False
    return account.check_password(password)


@never_cache
@require_POST
def web_session_login(request):
    """Authenticate React sign-in using Django sessions and CSRF protection."""
    try:
        data = json.loads(request.body)
    except (ValueError, UnicodeError):
        return JsonResponse({"error": "Invalid sign-in request."}, status=400)
    if not isinstance(data, dict) or any(
        not isinstance(data.get(key, ""), str) for key in ("username", "password", "next")
    ):
        return JsonResponse({"error": "Invalid sign-in request."}, status=400)

    if limited := throttle_response(request, "login", data.get("username", "")):
        return limited
    username, password = data.get("username", "").strip(), data.get("password", "")
    user = authenticate(request, username=username, password=password)
    if user is None:
        if has_pending_membership(username, password):
            return JsonResponse({"error": PENDING_MEMBERSHIP}, status=403)
        return JsonResponse({"error": "Invalid username or password."}, status=401)
    login(request, user)
    request.session.set_expiry(None if data.get("remember_me") is True else 0)
    next_url = data.get("next", "")
    if not url_has_allowed_host_and_scheme(
        next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
    ):
        next_url = reverse(authenticated_home(user))
    return JsonResponse({"redirect": next_url})


@require_POST
def logout_view(request):
    """End the current browser session through a POST-only action."""

    logout(request)
    return redirect("login")


def account_screen(request, mode, endpoint, submit=None, pk=None):
    """Mount a React account screen with Django-generated API URLs."""
    args = [] if pk is None else [pk]
    return render(request, "users/accounts.html", {
        "mode": mode,
        "endpoint": reverse(f"web-api-v1:{endpoint}", args=args),
        "submit": reverse(f"web-api-v1:{submit}", args=args) if submit else "",
    })


@never_cache
@church_admin_required
@require_GET
def user_list(request):
    """Host the React account directory."""
    return account_screen(request, "directory", "account_directory")


@never_cache
@church_admin_required
@require_GET
def user_create(request):
    """Host the React account creation form."""
    return account_screen(request, "create", "account_create_form", "account_create")


@never_cache
@church_admin_required
@require_GET
def user_edit(request, user_id):
    """Check scope before hosting the React account editor."""
    get_object_or_404(user_queryset_for_user(request.user), pk=user_id)
    return account_screen(request, "edit", "account_update_form", "account_update", user_id)


def legacy_account_action(request, user_id, action):
    """Keep existing POST action URLs using the same scoped account service."""
    account = get_object_or_404(user_queryset_for_user(request.user), pk=user_id)
    if action == "reset" and (limited := throttle_response(request, "staff_mail", str(account.pk))):
        return limited
    try:
        messages.success(request, perform_account_action(request, account, action))
    except HttpError as error:
        messages.error(request, str(error))
    return redirect("web_users")


@church_admin_required
@require_POST
def user_reset_password(request, user_id):
    """Request a reset for exactly one authorized user."""
    return legacy_account_action(request, user_id, "reset")


@church_admin_required
@require_POST
def user_activate(request, user_id):
    """Activate one authorized account."""
    return legacy_account_action(request, user_id, "activate")


@church_admin_required
@require_POST
def user_deactivate(request, user_id):
    """Deactivate one authorized account without allowing self-deactivation."""
    return legacy_account_action(request, user_id, "deactivate")


@never_cache
@login_required(login_url="login")
@require_GET
def profile_view(request):
    """Host the signed-in user's React profile, including member accounts."""
    return account_screen(request, "profile", "account_profile", "account_profile_update")


@login_required(login_url="login")
def profile_picture_view(request):
    """Return the signed-in user's private profile image response."""
    return profile_picture_response(request.user)


@never_cache
@login_required(login_url="login")
@require_GET
def change_password_view(request):
    """Host the React password-change form."""
    return account_screen(request, "password", "account_password_form", "account_password_change")
