from django.urls import reverse


# Links stay on their current Django routes until each workflow migrates.
GROUPS = (
    ("overview", "Overview", (
        ("dashboard", "web_dashboard", "Dashboard", "layout-dashboard", "", "dashboard"),
    )),
    ("church", "Church Management", (
        ("member_management", "web_jumuiya", "Jumuiya", "users-round", "", ""),
        ("member_management", "web_church_groups", "Church Groups", "music", "", ""),
        ("member_management", "web_members", "Members", "contact-round", "Washarika", ""),
        ("member_management", "web_member_approvals", "Member Approvals", "user-check", "Idhini za washarika", ""),
        ("church_admin", "web_users", "Users & Roles", "shield-check", "", ""),
    )),
    ("contributions", "Contributions", (
        ("church_admin", "web_categories", "Categories", "tags", "", ""),
        ("finance_management", "web_contribution_weeks", "Contribution Weeks", "calendar-days", "", ""),
        ("finance_management", "web_annual_targets", "Annual Targets", "target", "", ""),
        ("finance_management", "web_contributions", "Contributions", "hand-coins", "Sadaka", ""),
    )),
    ("reports", "Reports", (
        ("reports", "web_contribution_summary_report", "Contribution Reports", "chart-no-axes-combined", "", ""),
        ("reports", "web_member_statement_report", "Member Statements", "receipt-text", "", ""),
        ("reports", "web_weekly_collection_report", "Weekly Collection", "calendar-range", "", ""),
    )),
    ("communication", "Communication", (
        ("notifications", "web_notifications", "Notifications", "bell", "", ""),
    )),
    ("configuration", "Configuration", (
        ("church_admin", "web_churches", "Church Settings", "landmark", "", ""),
    )),
    ("system", "System", (
        ("system_admin", "admin:index", "Django Admin", "settings", "", ""),
        ("finance_management", "web_financial_years", "Financial Years", "calendar-cog", "", ""),
        ("audit", "web_audit_logs", "Audit Logs", "scroll-text", "", ""),
    )),
    ("own-records", "My Records", (
        ("own_records", "web_profile", "My Profile", "user-round", "Wasifu wangu", ""),
        ("own_records", "web_my_membership", "My Membership", "contact-round", "Usharika wangu", ""),
        ("own_records", "web_my_contributions", "My Contributions", "hand-coins", "Sadaka zangu", ""),
        ("own_records", "web_my_payments", "My Payments", "receipt-text", "Malipo yangu", ""),
        ("own_records", "web_my_messages", "My Messages", "bell", "Taarifa zangu", ""),
    )),
)


def staff_navigation(access):
    """Build the menu from role capabilities and the account's own records."""
    groups = []
    for key, label, entries in GROUPS:
        links = [
            {"key": page_key or route, "label": title, "caption": caption,
             "icon": icon, "href": reverse(route)}
            for capability, route, title, icon, caption, page_key in entries
            if access[capability]
        ]
        if links:
            groups.append({"key": key, "label": label, "links": links})
    return groups
