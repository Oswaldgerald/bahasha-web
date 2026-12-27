from django import forms
from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.http import Http404
from django.views.decorators.debug import sensitive_variables
from ninja import File, Router, UploadedFile

from api.common.errors import ApiError
from api.common.schemas import ErrorSchema
from audit_logs.services import create_audit_log
from categories.api.services import category_cards
from contribution_weeks.models import ContributionWeek
from financial_years.models import FinancialYear
from members.api.schemas import BootstrapSchema, MemberSchema, MemberUpdateSchema
from members.api.serializers import member_payload
from notifications.models import Notification, NotificationReceipt
from users.account_services import save_own_profile
from users.api.auth import member_bearer
from users.api.limits import enforce_limit
from users.forms import ProfileUpdateForm
from users.models import User
from users.phone_numbers import typed_phone_parts
from users.profile_pictures import validate_profile_picture
from users.profile_pictures import profile_picture_response


router = Router(auth=member_bearer, tags=["member"])


def hydrated_member(member):
    """Reload a member with relationships required by API serializers."""

    return (
        type(member)
        .objects.select_related("user", "church", "jumuiya")
        .prefetch_related("church_groups")
        .get(pk=member.pk)
    )


@router.get("/me", response=MemberSchema)
def get_me(request):
    """Return the authenticated member's current profile."""

    return member_payload(hydrated_member(request.auth.member))


def profile_form(user, payload):
    """Apply the website's profile rules, keeping any field that was not sent."""

    values = payload.model_dump(exclude_unset=True)
    code, local_number = typed_phone_parts(values.get("phone_number", user.phone_number))
    return ProfileUpdateForm({
        "full_name": values.get("full_name", user.full_name),
        "phone_country_code": code,
        "phone_number": local_number,
        "email": values.get("email", user.email) or "",
        "current_password": values.get("current_password") or "",
    }, instance=user)


def save_profile(request, form):
    """Save valid profile changes or explain why they were refused."""

    if not form.is_valid():
        raise ApiError(
            "VALIDATION_ERROR",
            "The profile could not be updated.",
            status=422,
            fields={name: list(messages) for name, messages in form.errors.items()},
        )
    try:
        save_own_profile(request, form)
    except IntegrityError as error:
        raise ApiError("STATE_CONFLICT", "The phone number is already in use.", status=409) from error


@router.patch(
    "/me",
    response={
        200: MemberSchema, 401: ErrorSchema, 403: ErrorSchema, 409: ErrorSchema,
        422: ErrorSchema, 429: ErrorSchema, 503: ErrorSchema,
    },
)
@sensitive_variables("payload", "form")
@transaction.atomic
def update_me(request, payload: MemberUpdateSchema):
    """Update the member's name, phone, and email under the website's rules."""

    if payload.current_password:
        # Stop a stolen session from being used to guess the current password.
        enforce_limit(request, "password_change", str(request.auth.user.pk))
    user = User.objects.select_for_update().get(pk=request.auth.user.pk)
    form = profile_form(user, payload)
    save_profile(request, form)
    create_audit_log(
        user=user,
        church=request.auth.member.church,
        action="PROFILE_UPDATED",
        description="Member updated their mobile profile.",
        entity_type="User",
        entity_id=user.pk,
        request=request,
    )
    return member_payload(hydrated_member(request.auth.member))


@router.get("/me/photo", response=None)
def get_photo(request):
    """Return the authenticated member's private profile photo."""

    try:
        return profile_picture_response(request.auth.user)
    except Http404 as error:
        raise ApiError(
            "NOT_FOUND",
            "The profile photo was not found.",
            status=404,
        ) from error


@router.post("/me/photo", response=MemberSchema)
def update_photo(request, photo: File[UploadedFile]):
    """Validate and replace the authenticated member's profile photo."""

    try:
        cleaned_photo = forms.ImageField().clean(photo)
        validate_profile_picture(cleaned_photo)
    except forms.ValidationError as error:
        raise ApiError(
            "VALIDATION_ERROR",
            "The profile photo is invalid.",
            status=422,
            fields={"photo": list(error.messages)},
        ) from error
    user = request.auth.user
    if user.profile_picture:
        user.profile_picture.delete(save=False)
    user.profile_picture = cleaned_photo
    user.save(update_fields=["profile_picture", "updated_at"])
    create_audit_log(
        user=user,
        church=request.auth.member.church,
        action="PROFILE_UPDATED",
        description="Member updated their mobile profile photo.",
        entity_type="User",
        entity_id=user.pk,
        request=request,
    )
    return member_payload(hydrated_member(request.auth.member))


@router.delete("/me/photo", response={204: None})
def delete_photo(request):
    """Remove the authenticated member's profile photo idempotently."""

    user = request.auth.user
    if user.profile_picture:
        user.profile_picture.delete(save=False)
        user.profile_picture = ""
        user.save(update_fields=["profile_picture", "updated_at"])
        create_audit_log(
            user=user,
            church=request.auth.member.church,
            action="PROFILE_UPDATED",
            description="Member removed their mobile profile photo.",
            entity_type="User",
            entity_id=user.pk,
            request=request,
        )
    return 204, None


@router.get("/bootstrap", response=BootstrapSchema)
def bootstrap(request):
    """Assemble the member dashboard, active period, cards, and capabilities."""

    member = hydrated_member(request.auth.member)
    active_year = (
        FinancialYear.objects.filter(church=member.church, is_active=True)
        .order_by("-year")
        .first()
    )
    active_week = None
    if active_year:
        active_week = (
            ContributionWeek.objects.filter(
                church=member.church,
                financial_year=active_year,
                is_active=True,
            )
            .order_by("-sunday_date")
            .first()
        )
    visible_notifications = Notification.objects.filter(
        church=member.church,
        status="SENT",
    ).filter(
        Q(target_role__isnull=True)
        | Q(target_role="")
        | Q(target_role__in=member.user.system_roles)
    )
    read_ids = NotificationReceipt.objects.filter(
        user=member.user,
        read_at__isnull=False,
    ).values_list("notification_id", flat=True)
    unread_count = visible_notifications.exclude(pk__in=read_ids).count()
    return {
        "member": member_payload(member),
        "active_period": {
            "financial_year": (
                {"id": active_year.public_id, "year": active_year.year}
                if active_year
                else None
            ),
            "week": (
                {
                    "id": active_week.public_id,
                    "number": active_week.week_number,
                    "sunday_date": active_week.sunday_date.isoformat(),
                    "is_closed": active_week.is_closed,
                }
                if active_week
                else None
            ),
        },
        "categories": category_cards(member, active_year),
        "unread_notifications_count": unread_count,
        "capabilities": {
            "payments_enabled": settings.PAYMENTS_ENABLED,
            "profile_photo_upload": True,
            "push_notifications": False,
        },
    }
