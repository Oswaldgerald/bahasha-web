from django.db.models import Q

from notifications.models import Notification


def notifications_for_member(member):
    """Return sent messages addressed to the member's church and roles."""

    return Notification.objects.filter(church=member.church_id, status="SENT").filter(
        Q(target_role__isnull=True)
        | Q(target_role="")
        | Q(target_role__in=member.user.system_roles)
    )
