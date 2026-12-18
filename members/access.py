from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404

from members.models import Member
from web.access import CHURCH_ADMIN_ROLES, STAFF_DASHBOARD_ROLES, scope_queryset_to_church


def can_exchange_member_csv(user):
    """Allow only church administrators and superusers to exchange member CSVs."""
    return user.is_superuser or bool(user.system_roles & CHURCH_ADMIN_ROLES)


def require_member_csv_access(user):
    """Reject CSV requests from roles without data exchange access."""
    if not can_exchange_member_csv(user):
        raise PermissionDenied("You do not have permission to exchange member data.")


def can_manage_member_account(user, account):
    """Prevent lower-privileged staff from changing protected linked accounts."""
    return user.is_superuser or not (
        account.is_superuser
        or account.is_staff
        or (
            not account.system_roles.isdisjoint(STAFF_DASHBOARD_ROLES)
            and user.system_roles.isdisjoint(CHURCH_ADMIN_ROLES)
        )
    )


def member_queryset_for_user(user):
    """Return member records scoped to the current church workspace."""
    queryset = Member.objects.select_related("user", "church", "jumuiya").prefetch_related("church_groups")
    return scope_queryset_to_church(queryset, user)


def manageable_member_for_user(user, member_id, *, lock=False):
    """Find a scoped member and enforce protection of their linked account."""
    queryset = member_queryset_for_user(user)
    if lock:
        queryset = queryset.select_for_update(of=("self", "user"))
    member = get_object_or_404(queryset, id=member_id)
    if not can_manage_member_account(user, member.user):
        raise PermissionDenied("You do not have permission to change this member account.")
    return member
