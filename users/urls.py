from django.contrib.auth import views as auth_views
from django.urls import path
from django.urls import reverse_lazy
from members import views as member_views

from . import views

urlpatterns = [
    path("", views.login_view, name="root_login"),
    path("login/", views.login_view, name="login"),
    path("web-api/session/login/", views.web_session_login, name="web_session_login"),
    path("register/", member_views.member_registration, name="member_registration"),
    path("web-api/members/register/", member_views.member_registration_create, name="web_member_registration_create"),
    path("register/complete/", member_views.member_registration_complete, name="member_registration_complete"),
    path("logout/", views.logout_view, name="logout"),
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="users/password_reset_form.html",
            email_template_name="users/password_reset_email.txt",
            subject_template_name="users/password_reset_subject.txt",
            success_url=reverse_lazy("password_reset_done"),
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="users/password_reset_done.html",
        ),
        name="password_reset_done",
    ),
    path(
        "password-reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="users/password_reset_confirm.html",
            success_url=reverse_lazy("password_reset_complete"),
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="users/password_reset_complete.html",
        ),
        name="password_reset_complete",
    ),
]
