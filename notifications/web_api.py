from datetime import datetime

from django.db import transaction
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from ninja import Router, Schema
from ninja.errors import HttpError

from audit_logs.services import create_audit_log
from notifications.models import Notification
from users.models import User
from web.access import NOTIFICATION_MANAGEMENT_ROLES, scope_queryset_to_church
from web.form_specs import FieldSpec, error_payload, form_spec
from web.forms import NotificationForm
from web.pagination import paginate_queryset

router = Router(tags=["Notifications"])


class Error(Schema):
    """An unauthorized notification request."""

    detail: str


class Page(Schema):
    """Pagination for a staff activity directory."""

    page: int
    pages: int
    start: int
    end: int
    count: int


class Notice(Schema):
    """A notification as seen by authorized church staff."""

    id: int
    title: str
    message: str
    church: str
    kind: str
    audience: str
    status: str
    status_label: str
    author: str
    sent_at: datetime | None


class Notices(Page):
    """Notification list and its authorized compose action."""

    items: list[Notice]
    create_url: str
    statuses: list[tuple[str, str]]


class Editor(Schema):
    """Scoped options for composing a new notification."""

    fields: dict[str, FieldSpec]
    cancel_url: str


class Input(Schema):
    """The message, intended audience, and optional workspace church."""

    church: int | None = None
    title: str
    message: str
    notification_type: str
    target_role: str = ""


class Errors(Schema):
    """Django validation messages grouped by field."""

    errors: dict[str, list[str]]


class Sent(Schema):
    """Destination after publishing the notification."""

    redirect: str


def page_data(page):
    """Expose paginator metadata without duplicating row serialization."""
    return {"page": page.number, "pages": page.paginator.num_pages, "start": page.start_index(),
            "end": page.end_index(), "count": page.paginator.count}


def require_notifications(actor):
    """Enforce the notification role gate before reading or publishing."""
    if not (actor.is_superuser or actor.system_roles & NOTIFICATION_MANAGEMENT_ROLES):
        raise HttpError(403, "You do not have permission to manage notifications.")


def notification_form(actor, data=None):
    """Build the existing Django form with active selectable churches."""
    form = NotificationForm(data, request_user=actor)
    church = form.fields["church"]
    if not church.disabled:
        church.queryset = church.queryset.filter(is_active=True)
    return form


@router.get("/", response={200: Notices, 401: Error, 403: Error})
def notification_directory(request, q: str = "", status: str = "", page: str = "1"):
    """List scoped notifications with search and delivery status filters."""
    actor = request.user
    require_notifications(actor)
    notices = scope_queryset_to_church(Notification.objects.select_related("church", "created_by"), actor)
    if q := q.strip()[:120]:
        notices = notices.filter(Q(title__icontains=q) | Q(message__icontains=q))
    if status in dict(Notification.STATUS_CHOICES):
        notices = notices.filter(status=status)
    result = paginate_queryset(request, notices.order_by("-created_at", "-pk"))
    roles = dict(User.ROLE_CHOICES)
    return {**page_data(result), "create_url": reverse("web_notification_create"), "statuses": Notification.STATUS_CHOICES,
            "items": [{"id": row.pk, "title": row.title, "message": row.message,
                       "church": row.church.church_name, "kind": row.get_notification_type_display(),
                       "audience": roles.get(row.target_role, row.target_role or "All users"),
                       "status": row.status, "status_label": row.get_status_display(),
                       "author": (row.created_by.full_name or row.created_by.username) if row.created_by else "System",
                       "sent_at": row.sent_at} for row in result]}


@router.get("/form/", response={200: Editor, 401: Error, 403: Error})
def notification_editor(request):
    """Return the church-scoped compose fields."""
    require_notifications(request.user)
    form = notification_form(request.user)
    return {"fields": {name: form_spec(form, name, field) for name, field in form.fields.items()},
            "cancel_url": reverse("web_notifications")}


@router.post("/", response={201: Sent, 401: Error, 403: Error, 422: Errors})
@transaction.atomic
def notification_publish(request, payload: Input):
    """Publish a notification to its existing inbox audience and audit it."""
    require_notifications(request.user)
    form = notification_form(request.user, payload.model_dump())
    if not form.is_valid():
        return 422, error_payload(form)
    notification = form.save(commit=False)
    notification.created_by = request.user
    notification.status = "SENT"
    notification.sent_at = timezone.now()
    notification.save()
    create_audit_log(user=request.user, church=notification.church, action="OTHER",
                     description=f"Sent notification: {notification.title}", entity_type="Notification",
                     entity_id=notification.pk, request=request)
    return 201, {"redirect": reverse("web_notifications")}
