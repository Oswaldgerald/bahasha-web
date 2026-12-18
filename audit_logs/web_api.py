from datetime import datetime

from django.db.models import Q
from ninja import Router, Schema
from ninja.errors import HttpError

from audit_logs.models import AuditLog
from notifications.web_api import Error, Page, page_data
from web.access import AUDIT_ACCESS_ROLES, scope_queryset_to_church
from web.pagination import paginate_queryset

router = Router(tags=["Audit"])


class Event(Schema):
    """A read-only audit record with no request-origin metadata."""

    id: int
    action: str
    actor: str
    church: str | None
    entity_type: str | None
    entity_id: str | None
    description: str
    created_at: datetime


class Events(Page):
    """A page of authorized audit activity and filter choices."""

    items: list[Event]
    actions: list[tuple[str, str]]


@router.get("/", response={200: Events, 401: Error, 403: Error})
def audit_directory(request, q: str = "", action: str = "", page: str = "1"):
    """Read immutable church-scoped audit activity, newest first."""
    actor = request.user
    if not (actor.is_superuser or actor.system_roles & AUDIT_ACCESS_ROLES):
        raise HttpError(403, "You do not have permission to view audit logs.")
    rows = scope_queryset_to_church(AuditLog.objects.select_related("user", "church"), actor)
    if q := q.strip()[:120]:
        rows = rows.filter(Q(description__icontains=q) | Q(user__full_name__icontains=q)
                           | Q(user__username__icontains=q) | Q(entity_type__icontains=q))
    if action in dict(AuditLog.ACTION_CHOICES):
        rows = rows.filter(action=action)
    result = paginate_queryset(request, rows.order_by("-created_at", "-pk"))
    return {**page_data(result), "actions": AuditLog.ACTION_CHOICES, "items": [{
        "id": row.pk, "action": row.get_action_display(), "actor": (row.user.full_name or row.user.username) if row.user else "System",
        "church": row.church.church_name if row.church else None, "entity_type": row.entity_type,
        "entity_id": row.entity_id, "description": row.description, "created_at": row.created_at,
    } for row in result]}
