from web.access import (
    AUDIT_ACCESS_ROLES,
    CHURCH_ADMIN_ROLES,
    FINANCE_MANAGEMENT_ROLES,
    MEMBER_MANAGEMENT_ROLES,
    NOTIFICATION_MANAGEMENT_ROLES,
    REPORT_ACCESS_ROLES,
    STAFF_DASHBOARD_ROLES,
)


PAGE_METADATA = {
    "web_dashboard": ("Dashboard", "layout-dashboard"),
    "web_members": ("Members", "users-round"),
    "web_member_approvals": ("Member Approvals", "user-check"),
    "web_member_create": ("Add Member", "contact-round"),
    "web_member_edit": ("Edit Member", "settings"),
    "web_member_detail": ("Member Profile", "contact-round"),
    "web_member_card": ("Bahasha Card", "contact-round"),
    "web_member_csv_import": ("Upload Members", "file-up"),
    "web_categories": ("Contribution Categories", "tags"),
    "web_category_create": ("Add Category", "tags"),
    "web_category_edit": ("Edit Category", "settings"),
    "web_financial_years": ("Financial Years", "calendar-range"),
    "web_financial_year_create": ("Add Financial Year", "calendar-range"),
    "web_financial_year_edit": ("Edit Financial Year", "calendar-cog"),
    "web_contribution_weeks": ("Contribution Weeks", "calendar-days"),
    "web_contribution_week_create": ("Add Contribution Week", "calendar-days"),
    "web_contribution_week_edit": ("Edit Contribution Week", "calendar-cog"),
    "web_contribution_week_generate": ("Generate Contribution Weeks", "calendar-cog"),
    "web_annual_targets": ("Annual Targets", "target"),
    "web_annual_target_create": ("Add Annual Target", "target"),
    "web_annual_target_edit": ("Edit Annual Target", "settings"),
    "web_contributions": ("Contributions", "hand-coins"),
    "web_contribution_create": ("Record Contribution", "hand-coins"),
    "web_contribution_edit": ("Edit Contribution", "settings"),
    "web_excel_uploads": ("Contribution Uploads", "file-spreadsheet"),
    "web_excel_upload_create": ("Upload Contributions", "file-spreadsheet"),
    "web_excel_upload_detail": ("Upload Details", "file-spreadsheet"),
    "web_contribution_summary_report": ("Contribution Summary", "chart-no-axes-combined"),
    "web_member_statement_report": ("Member Statements", "receipt-text"),
    "web_weekly_collection_report": ("Weekly Collection", "calendar-check-2"),
    "web_jumuiya": ("Jumuiya", "users-round"),
    "web_jumuiya_create": ("Add Jumuiya", "users-round"),
    "web_jumuiya_edit": ("Edit Jumuiya", "users-round"),
    "web_church_groups": ("Church Groups", "users-round"),
    "web_church_group_create": ("Add Church Group", "users-round"),
    "web_church_group_edit": ("Edit Church Group", "settings"),
    "web_users": ("Users & Roles", "shield-check"),
    "web_user_create": ("Add User", "users-round"),
    "web_user_edit": ("Edit User", "settings"),
    "web_user_reset_password": ("Reset Password", "key-round"),
    "web_churches": ("Church Settings", "landmark"),
    "web_church_create": ("Add Church", "landmark"),
    "web_church_edit": ("Edit Church", "landmark"),
    "web_audit_logs": ("Audit Logs", "scroll-text"),
    "web_notifications": ("Notifications", "bell"),
    "web_notification_create": ("Send Notification", "bell"),
    "web_profile": ("My Profile", "user-round"),
    "web_my_membership": ("My Membership", "contact-round"),
    "web_my_contributions": ("My Contributions", "hand-coins"),
    "web_my_payments": ("My Payments", "receipt-text"),
    "web_my_messages": ("My Messages", "bell"),
    "web_change_password": ("Change Password", "key-round"),
}

DEFAULT_PAGE = ("Bahasha", "landmark")


def current_page(request):
    """Provide navigation title, icon, and section metadata for the current URL."""

    resolver_match = getattr(request, "resolver_match", None)
    route_name = resolver_match.url_name if resolver_match else None
    title, icon = PAGE_METADATA.get(route_name, DEFAULT_PAGE)
    return {
        "workspace_church": current_workspace(request),
        "current_page": {"title": title, "icon": icon},
        "access": staff_capabilities(request.user),
    }


def current_workspace(request):
    """Return the church resolved for the session, or None for an unscoped request."""
    user = request.user
    if not user.is_authenticated:
        return None
    return getattr(request, "workspace_church", None) if user.is_superuser else user.church


def staff_capabilities(user):
    """Share the same role-to-capability mapping across both shells."""
    is_superuser = user.is_authenticated and user.is_superuser
    roles = user.system_roles if user.is_authenticated else set()
    return {
        "dashboard": is_superuser or bool(roles & STAFF_DASHBOARD_ROLES),
        "church_admin": is_superuser or bool(roles & CHURCH_ADMIN_ROLES),
        "member_management": is_superuser or bool(roles & MEMBER_MANAGEMENT_ROLES),
        "finance_management": is_superuser or bool(roles & FINANCE_MANAGEMENT_ROLES),
        "reports": is_superuser or bool(roles & REPORT_ACCESS_ROLES),
        "notifications": is_superuser or bool(roles & NOTIFICATION_MANAGEMENT_ROLES),
        "audit": is_superuser or bool(roles & AUDIT_ACCESS_ROLES),
        "system_admin": is_superuser,
    }
