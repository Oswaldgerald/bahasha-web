from functools import wraps

from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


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


def scope_queryset_to_church(queryset, user, church_field="church"):
    """Apply a reusable church filter while leaving superusers unrestricted."""

    if user.is_superuser:
        return queryset
    if not user.church_id:
        return queryset.none()
    lookup = "pk" if church_field == "pk" else f"{church_field}_id"
    return queryset.filter(**{lookup: user.church_id})
