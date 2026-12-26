from django.urls import path
from members import views as member_views
from members import application_access

from . import views
from .recovery import RecoveryConfirmScreen, recovery_complete, recovery_request, recovery_sent
from .recovery import SetupConfirmScreen, account_setup_complete

urlpatterns = [
    path("", views.login_view, name="root_login"),
    path("login/", views.login_view, name="login"),
    path("web-api/session/login/", views.web_session_login, name="web_session_login"),
    path("register/", member_views.member_registration, name="member_registration"),
    path("web-api/members/register/", member_views.member_registration_create, name="web_member_registration_create"),
    path("register/membership/", member_views.member_registration_lookup, name="member_registration_lookup"),
    path("register/application/email-code/", application_access.email_code, name="member_application_email_code"),
    path("register/application/verify/", application_access.verify_code, name="member_application_verify"),
    path("register/application/update/", application_access.update_application, name="member_application_update"),
    path("web/members/<int:member_id>/application-code/", application_access.issue_code, name="member_application_code"),
    path("register/complete/", member_views.member_registration_complete, name="member_registration_complete"),
    path("logout/", views.logout_view, name="logout"),
    path("account-setup/complete/", account_setup_complete, name="account_setup_complete"),
    path("account-setup/<uidb64>/<token>/", SetupConfirmScreen.as_view(), name="account_setup_confirm"),
    path(
        "password-reset/",
        recovery_request,
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        recovery_sent,
        name="password_reset_done",
    ),
    path(
        "password-reset/<uidb64>/<token>/",
        RecoveryConfirmScreen.as_view(),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        recovery_complete,
        name="password_reset_complete",
    ),
]
