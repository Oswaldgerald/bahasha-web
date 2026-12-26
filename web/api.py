from datetime import date, datetime
from decimal import Decimal

from django.urls import reverse
from django.conf import settings
from ninja import NinjaAPI, Schema
from ninja.errors import HttpError
from ninja.security import django_auth

from dashboard.services import dashboard_data
from churches.web_api import router as configuration_router
from users.web_api import router as accounts_router
from web.finance_api import router as finance_router
from excel_uploads.web_api import router as contributions_router
from reports.web_api import router as reports_router
from notifications.web_api import router as notifications_router
from audit_logs.web_api import router as audit_router
from members.models import Member
from members.web_details import router as own_details_router
from members.web_records import router as own_records_router
from members.web_editor import router as members_router
from web.context_processors import current_workspace, staff_capabilities
from web.navigation import staff_navigation


class Error(Schema):
    """Describe an authentication or authorization failure."""

    detail: str


class NavigationLink(Schema):
    """Describe a single destination in the staff sidebar."""

    key: str
    label: str
    caption: str
    icon: str
    href: str


class NavigationGroup(Schema):
    """Group related staff destinations under a shared heading."""

    key: str
    label: str
    links: list[NavigationLink]


class Workspace(Schema):
    """Identify the church selected for the current session."""

    id: int
    name: str


class StaffIdentity(Schema):
    """Provide the display identity and account roles for the shell."""

    name: str
    primary_role: str
    roles: list[str]
    picture_url: str | None


class StaffSession(Schema):
    """Define the staff shell bootstrap response."""

    user: StaffIdentity
    workspace: Workspace | None
    capabilities: dict[str, bool]
    navigation: list[NavigationGroup]
    urls: dict[str, str]


class ActiveWeek(Schema):
    """Identify an active weekly contribution period by date and number."""

    week_number: int
    sunday_date: date


class CategoryPerformance(Schema):
    """Represent target progress for a contribution category."""

    category: str
    total_target: Decimal
    total_contributed: Decimal
    total_remaining: Decimal
    completion_percentage: Decimal


class RecentUpload(Schema):
    """Summarize a recent contribution file without exposing its storage URL."""

    file_name: str
    uploaded_at: datetime
    status: str


class RecentContribution(Schema):
    """Summarize a recent posted contribution without member identifiers."""

    category: str
    contribution_date: date
    amount: Decimal


class Dashboard(Schema):
    """Return active-year totals plus workspace-wide counts and activity."""

    total_churches: int
    total_members: int
    approved_members: int
    pending_members: int
    total_contributions: int
    total_contributed: Decimal
    total_opening: Decimal
    total_target: Decimal
    overall_completion: Decimal
    total_uploads: int
    pending_uploads: int
    failed_uploads: int
    active_years: list[int]
    active_weeks: list[ActiveWeek]
    churches_without_year: int
    category_performance: list[CategoryPerformance]
    recent_uploads: list[RecentUpload]
    recent_contributions: list[RecentContribution]


web_api = NinjaAPI(
    title="Bahasha Staff Web API",
    version="1.0",
    urls_namespace="web-api-v1",
    auth=django_auth,
    docs_url="/docs" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)
web_api.add_router("/members", members_router)
web_api.add_router("/configuration", configuration_router)
web_api.add_router("/accounts", accounts_router)
web_api.add_router("/accounts", own_details_router)
web_api.add_router("/my-records", own_records_router)
web_api.add_router("/finance-setup", finance_router)
web_api.add_router("/contributions", contributions_router)
web_api.add_router("/reports", reports_router)
web_api.add_router("/notifications", notifications_router)
web_api.add_router("/audit", audit_router)


def require_staff(request):
    """Enforce the same staff role requirement as the dashboard page."""
    capabilities = staff_capabilities(request.user)
    if not capabilities["dashboard"]:
        raise HttpError(403, "Staff dashboard access is required.")
    return capabilities


@web_api.get("/session/", response={200: StaffSession, 401: Error, 403: Error})
def session(request):
    """Return the signed-in staff identity and permitted workspace navigation."""
    access = require_staff(request)
    return session_payload(request, access)


def session_payload(request, access):
    """Serialize shell identity, adding own records for accounts with a member record."""
    user = request.user
    workspace = current_workspace(request)
    access = {**access, "own_records": Member.objects.filter(user=user).exists()}
    return {
        "user": {
            "name": user.full_name or user.username,
            "primary_role": user.get_role_display(),
            "roles": user.system_role_labels,
            "picture_url": reverse("web_profile_picture") if user.profile_picture else None,
        },
        "workspace": {"id": workspace.pk, "name": workspace.church_name} if workspace else None,
        "capabilities": access,
        "navigation": staff_navigation(access),
        "urls": {
            "profile": reverse("web_profile"),
            "change_password": reverse("web_change_password"),
            "logout": reverse("logout"),
            "report": reverse("web_contribution_summary_report"),
            "record_contribution": reverse("web_contribution_create"),
            "weeks": reverse("web_contribution_weeks"),
            "targets": reverse("web_annual_targets"),
            "uploads": f'{reverse("web_contributions")}?tab=uploads',
        },
    }


@web_api.get("/accounts/session/", response={200: StaffSession, 401: Error})
def account_session(request):
    """Return shell identity for any signed-in account, including Washarika."""
    return session_payload(request, staff_capabilities(request.user))


@web_api.get("/dashboard/", response={200: Dashboard, 401: Error, 403: Error})
def dashboard(request):
    """Return scoped metrics, period, category performance, and activity."""
    access = require_staff(request)
    return dashboard_data(request.user, include_uploads=access["finance_management"])
