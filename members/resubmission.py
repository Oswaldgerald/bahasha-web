"""Let a rejected applicant register again without losing the earlier decision."""

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from .models import ApplicationAccessCode, Member
from .services import update_member

HISTORY = ("contributions", "annual_targets", "payment_intents", "excel_upload_rows")


def can_resubmit(member):
    """Protect staff accounts and records that already hold church finances."""
    user = member.user
    privileged = user.is_staff or user.is_superuser or user.system_roles != {"MEMBER"}
    return not privileged and not any(getattr(member, name).exists() for name in HISTORY)


def find_rejected_application(phone_number):
    """Return the replaceable rejected application registered to this phone."""
    member = Member.objects.select_related("user").filter(
        approval_status="REJECTED",
        user__phone_number__in=[phone_number, phone_number.removeprefix("+")],
    ).first()
    return member if member and can_resubmit(member) else None


@transaction.atomic
def resubmit_application(member_id, data, *, profile):
    """Return a rejected application to the queue with its newly entered details."""
    member = Member.objects.select_related("user").select_for_update(of=("self", "user")).get(pk=member_id)
    if member.approval_status != "REJECTED" or not can_resubmit(member):
        raise ValidationError("This application can no longer be replaced.")
    member.last_rejected_at = member.last_rejected_at or member.updated_at
    member.created_at = timezone.now()
    member.user.set_password(data["password"])
    ApplicationAccessCode.objects.filter(member=member).delete()
    return update_member(member, {
        **data, "approval_status": "PENDING", "is_active": False, "remove_picture": True,
        "bahasha_number": member.bahasha_number, "demographics": member.demographics,
    }, profile=profile)
