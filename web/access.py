from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.utils.cache import add_never_cache_headers

from churches.models import Church


CHURCH_ADMIN_ROLES = {"ADMIN", "MAIN_PASTOR"}
MEMBER_MANAGEMENT_ROLES = CHURCH_ADMIN_ROLES | {
    "ASSISTANT_PASTOR",
    "CONGREGATION_ELDER",
}
FINANCE_MANAGEMENT_ROLES = CHURCH_ADMIN_ROLES | {"FINANCE_OFFICER"}
REPORT_ACCESS_ROLES = MEMBER_MANAGEMENT_ROLES | {"FINANCE_OFFICER", "AUDITOR"}
NOTIFICATION_MANAGEMENT_ROLES = CHURCH_ADMIN_ROLES | {"ASSISTANT_PASTOR"}
AUDIT_ACCESS_ROLES = CHURCH_ADMIN_ROLES | {"AUDITOR"}
STAFF_DASHBOARD_ROLES = REPORT_ACCESS_ROLES


def role_required(*roles):
    """Restrict a browser view to authenticated users with approved roles."""

    allowed_roles = set(roles)

    def decorator(view_func):
        """Wrap a view with authentication and role authorization checks."""

        @wraps(view_func)
        def wrapped(request, *args, **kwargs):
            """Authorize the request before delegating to the original view."""

            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path(), login_url="login")
            if request.user.is_superuser or not request.user.system_roles.isdisjoint(allowed_roles):
                return view_func(request, *args, **kwargs)
            raise PermissionDenied("You do not have permission to access this page.")

        return wrapped

    return decorator


def superuser_required(view_func):
    """Restrict a browser view to authenticated Django superusers."""

    @wraps(view_func)
    def wrapped(request, *args, **kwargs):
        """Authorize superuser access before calling the wrapped view."""

        if not request.user.is_authenticated:
            return redirect_to_login(request.get_full_path(), login_url="login")
        if request.user.is_superuser:
            return view_func(request, *args, **kwargs)
        raise PermissionDenied("Only a system administrator can access this page.")

    return wrapped


church_admin_required = role_required(*CHURCH_ADMIN_ROLES)
member_management_required = role_required(*MEMBER_MANAGEMENT_ROLES)
finance_management_required = role_required(*FINANCE_MANAGEMENT_ROLES)
report_access_required = role_required(*REPORT_ACCESS_ROLES)
notification_management_required = role_required(*NOTIFICATION_MANAGEMENT_ROLES)
audit_access_required = role_required(*AUDIT_ACCESS_ROLES)
staff_dashboard_required = role_required(*STAFF_DASHBOARD_ROLES)


def workspace_church_id(user):
    """Return the configured workspace or the church assigned to staff."""

    if user.is_superuser:
        return getattr(user, "workspace_church_id", None)
    return user.church_id


def scope_queryset_to_church(queryset, user, church_field="church"):
    """Filter to the workspace, retaining a superuser's all-church mode."""

    church_id = workspace_church_id(user)
    if user.is_superuser and not church_id:
        return queryset
    if not church_id:
        return queryset.none()
    lookup = "pk" if church_field == "pk" else f"{church_field}_id"
    return queryset.filter(**{lookup: church_id})


def inherit_church_field(form, user):
    """Lock a church form field to the workspace at display and validation."""

    if not user:
        return
    field = form.fields["church"]
    church_id = workspace_church_id(user)
    if not church_id and user.is_superuser:
        return
    field.queryset = field.queryset.filter(pk=church_id)
    field.disabled = True
    field.empty_label = None if church_id else "No church assigned"
    form.initial["church"] = church_id
    field.widget.attrs["data-native-select"] = "true"


class ChurchWorkspaceMiddleware:
    """Resolve a superuser's session workspace or the only active church."""

    session_key = "workspace_church_id"

    def __init__(self, get_response):
        """Store the next middleware or view handler."""
        self.get_response = get_response

    def __call__(self, request):
        """Attach the working church without changing account ownership."""
        if (
            request.path_info.startswith(("/web/", "/web-api/v1/"))
            and request.user.is_authenticated
            and request.user.is_superuser
        ):
            active_churches = Church.objects.filter(is_active=True)
            first_churches = list(active_churches.order_by("pk")[:2])
            request.single_church_workspace = len(first_churches) == 1
            selected_id = request.session.get(self.session_key)
            if request.single_church_workspace:
                church = first_churches[0]
            elif selected_id and first_churches:
                church = active_churches.filter(pk=selected_id).first()
            else:
                church = None

            if selected_id and (not church or church.pk != selected_id):
                request.session.pop(self.session_key, None)
            if church:
                request.user.workspace_church_id = church.pk
                request.workspace_church = church
        response = self.get_response(request)
        if request.path_info.startswith("/web-api/v1/"):
            add_never_cache_headers(response)
        return response
