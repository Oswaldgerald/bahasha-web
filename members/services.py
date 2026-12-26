from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from audit_logs.services import create_audit_log
from members.access import manageable_member_for_user
from users.models import User

from .bahasha_numbers import next_number
from .models import Member

REGISTRATION_ATTEMPTS = 3


def validate_church_groups(church, church_groups):
    """Ensure every selected group belongs to the member's church."""

    invalid_groups = [
        group.name for group in church_groups if group.church_id != church.id
    ]
    if invalid_groups:
        raise ValidationError(
            {"church_groups": "All church groups must belong to the selected church."}
        )


@transaction.atomic
def create_member(data, *, profile=None):
    """Atomically create a user, member profile, photo, and group memberships."""

    church_groups = list(data.get("church_groups") or [])
    validate_church_groups(data["church"], church_groups)
    is_approved = data["approval_status"] == "APPROVED"
    is_active = is_approved and data.get("is_active", True)
    user = User(
        username=data["username"],
        full_name=data["full_name"],
        phone_number=data["phone_number"],
        email=data.get("email", ""),
        church=data["church"],
        role="MEMBER",
        is_active=is_active,
    )
    if data.get("password"):
        user.set_password(data["password"])
    else:
        user.set_unusable_password()
    user.full_clean()
    user.save()

    member = Member(
        user=user,
        church=data["church"],
        jumuiya=data.get("jumuiya"),
        bahasha_number=data["bahasha_number"],
        gender=data.get("gender") or None,
        marital_status=data.get("marital_status") or None,
        demographics=data.get("demographics") or "",
        approval_status=data["approval_status"],
        approved_at=timezone.now() if is_approved else None,
        is_active=is_active,
        **(profile or {}),
    )
    member.full_clean()
    member.save()
    member.church_groups.set(church_groups)
    if data.get("profile_picture"):
        user.profile_picture = data["profile_picture"]
        user.save(update_fields=["profile_picture", "updated_at"])
    return member


@transaction.atomic
def register_member(data, *, profile):
    """Create a pending account with a generated Bahasha number."""
    for attempt in range(1, REGISTRATION_ATTEMPTS + 1):
        number = next_number()
        try:
            return create_member(
                {**data, "approval_status": "PENDING", "bahasha_number": number},
                profile=profile,
            )
        except (IntegrityError, ValidationError):
            # Staff can assign the same number by hand while this one is being saved.
            taken = Member.objects.filter(bahasha_number=number).exists()
            if not taken or attempt == REGISTRATION_ATTEMPTS:
                raise


@transaction.atomic
def update_member(member, data, *, profile=None):
    """Atomically update linked account and membership details."""

    church_groups = list(data.get("church_groups") or [])
    validate_church_groups(data["church"], church_groups)
    user = member.user
    original_picture_name = user.profile_picture.name if user.profile_picture else ""
    new_picture = data.get("profile_picture")
    remove_picture = data.get("remove_picture", False)
    user.username = data["username"]
    user.full_name = data["full_name"]
    user.phone_number = data["phone_number"]
    user.email = data.get("email", "")
    user.church = data["church"]
    is_approved = data["approval_status"] == "APPROVED"
    user.is_active = data["is_active"] and is_approved

    member.church = data["church"]
    member.jumuiya = data.get("jumuiya")
    member.bahasha_number = data["bahasha_number"]
    member.gender = data.get("gender") or None
    member.marital_status = data.get("marital_status") or None
    member.demographics = data.get("demographics") or ""
    if data["approval_status"] == "REJECTED" != member.approval_status:
        member.last_rejected_at = timezone.now()
    member.approval_status = data["approval_status"]
    member.is_active = data["is_active"] and is_approved
    for name, value in (profile or {}).items():
        setattr(member, name, value)

    if member.approval_status == "APPROVED":
        member.approved_at = member.approved_at or timezone.now()
    else:
        member.approved_at = None

    if member.approval_status == "REJECTED":
        member.is_active = False
        user.is_active = False

    user.full_clean()
    member.full_clean()
    user.save()
    member.save()
    member.church_groups.set(church_groups)
    if remove_picture or new_picture:
        user.profile_picture = new_picture if new_picture else None
        user.save(update_fields=["profile_picture", "updated_at"])
        if original_picture_name and original_picture_name != user.profile_picture.name:
            storage = user._meta.get_field("profile_picture").storage
            transaction.on_commit(lambda: storage.delete(original_picture_name))
    return member


@transaction.atomic
def approve_member(member):
    """Mark a member approved and record the approval timestamp."""

    member.approval_status = "APPROVED"
    member.approved_at = timezone.now()
    member.is_active = True
    member.user.is_active = True
    member.user.save(update_fields=["is_active", "updated_at"])
    member.save(
        update_fields=["approval_status", "approved_at", "is_active", "updated_at"]
    )
    return member


@transaction.atomic
def reject_member(member):
    """Reject a member and make the membership unavailable for sign-in."""

    member.approval_status = "REJECTED"
    member.last_rejected_at = timezone.now()
    member.approved_at = None
    member.is_active = False
    member.user.is_active = False
    member.user.save(update_fields=["is_active", "updated_at"])
    member.save(
        update_fields=["approval_status", "approved_at", "last_rejected_at", "is_active", "updated_at"]
    )
    return member


class MemberAlreadyReviewed(Exception):
    """Indicate that an application is no longer pending."""


@transaction.atomic
def review_member(request, member_id, *, approved):
    """Lock, review, and audit a pending application as one operation."""
    member = manageable_member_for_user(request.user, member_id, lock=True)
    if member.approval_status != "PENDING":
        raise MemberAlreadyReviewed("This application has already been reviewed.")
    if approved:
        approve_member(member)
    else:
        reject_member(member)
    status = "approved" if approved else "rejected"
    create_audit_log(
        user=request.user,
        church=member.church,
        action=f"MEMBER_{status.upper()}",
        description=f"{status.title()} member {member.user.full_name}.",
        entity_type="Member",
        entity_id=member.pk,
        request=request,
    )
    return member
