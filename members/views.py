from django.conf import settings
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET, require_POST

from audit_logs.services import create_audit_log
from churches.models import ChurchGroup
from jumuiya.models import Jumuiya
from users.profile_pictures import profile_picture_response
from users.phone_numbers import normalize_phone_number, split_phone_number
from users.rate_limits import throttle_response
from users.public_auth import public_auth_screen
from members.access import (
    manageable_member_for_user,
    member_queryset_for_user,
    require_member_csv_access,
)
from members.services import MemberAlreadyReviewed, review_member
from members.web_editor import csv_download
from .models import Member
from .registration_forms import MemberRegistrationForm
from .resubmission import GRANT_KEY, ResubmissionVerificationRequired
from web.access import (
    member_management_required,
    scope_queryset_to_church,
)


@never_cache
@require_GET
def member_registration(request):
    """Serve the React registration shell with current public form choices."""
    page_url = reverse("member_registration")
    access = {
        "signedIn": request.user.is_authenticated,
        "loginUrl": reverse("login"),
        "memberLoginUrl": reverse("login", query={"next": f"{page_url}?tab=existing"}),
        "lookupUrl": reverse("member_registration_lookup"),
        "emailApplicationCodeUrl": (
            reverse("member_application_email_code") if settings.APPLICATION_EMAIL_VERIFICATION else None
        ),
        "verifyApplicationUrl": reverse("member_application_verify"),
        "updateApplicationUrl": reverse("member_application_update"),
        "csrfToken": get_token(request),
    }
    if request.user.is_authenticated:
        return render(request, "members/register.html", {"registration_data": access})
    form = MemberRegistrationForm()
    choices = {
        name: [[str(value), str(label)] for value, label in field.widget.choices]
        for name, field in form.fields.items()
        if name not in {"jumuiya", "church_groups"} and hasattr(field.widget, "choices") and not field.disabled
    }
    communities = {}
    active_churches = form.fields["church"].queryset
    for church_id, pk, name in Jumuiya.objects.filter(
        church__in=active_churches, is_active=True,
    ).values_list("church_id", "pk", "name"):
        communities.setdefault(str(church_id), []).append([str(pk), name])
    groups = {}
    for church_id, pk, name in ChurchGroup.objects.filter(
        church__in=active_churches, is_active=True,
    ).order_by("kind", "name", "pk").values_list("church_id", "pk", "name"):
        groups.setdefault(str(church_id), []).append([str(pk), name])
    return render(request, "members/register.html", {"registration_data": {
        **access,
        "available": form.has_active_church,
        "fields": {
            name: {
                "required": field.required,
                "maxLength": getattr(field, "max_length", None),
                "searchHint": field.widget.attrs.get("data-search-placeholder"),
            }
            for name, field in form.fields.items() if not field.disabled
        },
        "choices": choices,
        "communities": communities,
        "groups": groups,
        "fixedChurch": str(form.initial.get("church") or ""),
        "countryCode": str(form["phone_country_code"].value() or ""),
        "submitUrl": reverse("web_member_registration_create"),
    }})


@never_cache
@require_POST
def member_registration_lookup(request):
    """Match an identifier against the signed-in member's own record."""
    if not request.user.is_authenticated:
        return JsonResponse({"error": "Sign in to check your membership."}, status=401)
    number = request.POST.get("bahasha_number", "").strip()
    phone = request.POST.get("phone_number", "").strip()
    if bool(number) == bool(phone):
        return JsonResponse({"error": "Enter either a Bahasha number or a phone number."}, status=400)
    members = Member.objects.filter(user=request.user)
    if phone:
        if len(phone) > 30 or any(char not in "+0123456789 ()-" for char in phone):
            return JsonResponse({"error": "Enter a valid phone number."}, status=400)
        try:
            country, local = split_phone_number(phone) if phone.startswith("+") else ("255", phone)
            entered = normalize_phone_number(country, local)
            registered = normalize_phone_number(*split_phone_number(request.user.phone_number))
        except ValidationError:
            return JsonResponse({"error": "Enter a valid phone number."}, status=400)
        member = members.first() if entered == registered else None
    elif len(number) > Member._meta.get_field("bahasha_number").max_length:
        return JsonResponse({"error": "Enter a valid Bahasha number."}, status=400)
    else:
        member = members.filter(bahasha_number__iexact=number).first()
    if not member:
        return JsonResponse({"error": "That number does not match your account."}, status=404)
    return JsonResponse({
        "number": member.bahasha_number,
        "approval": member.get_approval_status_display(),
        "active": member.is_active,
        "editUrl": reverse("web_profile"),
    })


@never_cache
@require_POST
def member_registration_create(request):
    """Validate a public multipart submission and create a pending member."""
    if request.user.is_authenticated:
        return JsonResponse({"error": "You are already signed in."}, status=403)
    if limited := throttle_response(request, "registration"):
        return limited
    form = MemberRegistrationForm(request.POST, request.FILES)
    if not form.has_active_church:
        return JsonResponse({"error": "Registration is unavailable. Contact your church office."}, status=409)
    if form.is_valid():
        try:
            with transaction.atomic():
                member = form.save(resubmission_grant=request.session.get(GRANT_KEY))
                create_audit_log(
                    user=member.user, church=member.church, action="MEMBER_CREATED",
                    description="Member registered again after an earlier rejection."
                    if form.rejected_application else "Member submitted a registration for approval.",
                    entity_type="Member", entity_id=member.pk, request=request,
                )
        except ResubmissionVerificationRequired:
            return JsonResponse({
                "resubmissionVerificationRequired": bool(settings.APPLICATION_EMAIL_VERIFICATION),
                "error": "Verify your registered email before submitting again." if settings.APPLICATION_EMAIL_VERIFICATION
                else "Email verification is unavailable. Contact your church office to register again.",
            }, status=409)
        except (IntegrityError, ValidationError):
            form.add_error(None, "Registration could not be saved. Contact your church office if you already have an account.")
        else:
            if form.rejected_application:
                request.session.pop(GRANT_KEY, None)
            request.session["member_registration_submitted"] = True
            return JsonResponse({"redirect": reverse("member_registration_complete")}, status=201)
    return JsonResponse({"errors": form.errors.get_json_data()}, status=422)


@never_cache
@require_GET
def member_registration_complete(request):
    """Show the confirmation only after a successful submission."""
    if not request.session.pop("member_registration_submitted", False):
        return redirect("member_registration")
    return public_auth_screen(request, "registration")


@never_cache
@member_management_required
def member_card(request, member_id):
    """Host the printable React card for an authorized member."""
    return member_profile_host(request, member_id, "card")


@never_cache
@member_management_required
def member_list(request):
    """Host the React member directory."""
    return render(request, "members/react.html")


@never_cache
@member_management_required
def member_approvals(request):
    """Host the React member approval queue."""
    return render(request, "members/react.html", {"approval_queue": True})


@never_cache
@member_management_required
@require_GET
def member_csv_import(request):
    """Host the React CSV importer for users with bulk data access."""
    require_member_csv_access(request.user)
    return member_screen(request, "csv", "member_csv_options", "member_csv_upload")


@never_cache
@member_management_required
def member_csv_export(request):
    """Keep the legacy export URL available with its original access rules."""
    require_member_csv_access(request.user)
    return csv_download(member_queryset_for_user(request.user).order_by("user__full_name", "pk"), "bahasha-members.csv")


@never_cache
@member_management_required
def member_csv_template(request):
    """Keep the legacy template download URL available."""
    require_member_csv_access(request.user)
    return csv_download([], "member-import-template.csv")


@member_management_required
def member_jumuiya_options(request):
    """Return Jumuiya options for the selected authorized church."""

    church_id = request.GET.get("church_id")
    if not church_id or not church_id.isascii() or not church_id.isdecimal() or len(church_id) >= 19:
        return JsonResponse({"options": [], "groups": []})

    jumuiya = Jumuiya.objects.filter(church_id=church_id, is_active=True)
    church_groups = ChurchGroup.objects.filter(church_id=church_id, is_active=True)
    jumuiya = scope_queryset_to_church(jumuiya, request.user)
    church_groups = scope_queryset_to_church(church_groups, request.user)

    return JsonResponse(
        {
            "options": [
                {"value": item.id, "label": item.name}
                for item in jumuiya.order_by("name")
            ],
            "groups": [
                {"value": group.id, "label": group.name}
                for group in church_groups.order_by("kind", "name", "pk")
            ],
        }
    )


@member_management_required
@require_POST
def approve_member(request, member_id):
    """Approve a pending member and record the administrative action."""

    try:
        member = review_member(request, member_id, approved=True)
    except MemberAlreadyReviewed as exc:
        messages.warning(request, str(exc))
    else:
        messages.success(request, f"{member.user.full_name} approved successfully.")

    return redirect("web_member_approvals" if request.POST.get("from_approvals") == "1" else "web_members")


@member_management_required
@require_POST
def reject_member(request, member_id):
    """Reject a pending member and revoke mobile eligibility."""

    try:
        member = review_member(request, member_id, approved=False)
    except MemberAlreadyReviewed as exc:
        messages.warning(request, str(exc))
    else:
        messages.success(request, f"{member.user.full_name} rejected.")

    return redirect("web_member_approvals" if request.POST.get("from_approvals") == "1" else "web_members")


def member_profile_host(request, member_id, mode):
    """Check scope before hosting a profile or printable card."""
    get_object_or_404(member_queryset_for_user(request.user), pk=member_id)
    return member_screen(request, mode, "member_profile", member_id=member_id)


@never_cache
@member_management_required
def member_detail(request, member_id):
    """Host the React member profile."""
    return member_profile_host(request, member_id, "profile")


@member_management_required
def member_profile_picture(request, member_id):
    """Return an authorized member's private profile picture."""

    member = get_object_or_404(member_queryset_for_user(request.user), id=member_id)
    return profile_picture_response(member.user)


def member_screen(request, mode, data_endpoint, submit_endpoint=None, member_id=None):
    """Mount a staff member screen with its versioned API URLs."""
    args = [] if member_id is None else [member_id]
    return render(request, "members/screen.html", {
        "mode": mode,
        "data_url": reverse(f"web-api-v1:{data_endpoint}", args=args),
        "submit_url": reverse(f"web-api-v1:{submit_endpoint}", args=args) if submit_endpoint else "",
    })


@never_cache
@member_management_required
@require_GET
def member_create(request):
    """Host the React Add Member screen."""
    return member_screen(request, "create", "member_create_options", "member_create")


@never_cache
@member_management_required
@require_GET
def member_edit(request, member_id):
    """Host the React editor after checking account-level permissions."""
    manageable_member_for_user(request.user, member_id)
    return member_screen(request, "edit", "member_edit_options", "member_update", member_id)
