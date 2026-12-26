from django.contrib.auth.forms import PasswordResetForm
from django.db import transaction

from audit_logs.services import create_audit_log
from users.models import User
from web.access import scope_queryset_to_church


def user_queryset_for_user(actor):
    """Scope managed accounts and hide Django administrators from church staff."""
    queryset = User.objects.select_related("church").order_by("full_name", "pk")
    if not actor.is_superuser:
        queryset = queryset.filter(is_staff=False, is_superuser=False)
    return scope_queryset_to_church(queryset, actor)


class TargetedPasswordResetForm(PasswordResetForm):
    """Send a staff-requested link only to the exact account selected."""

    def __init__(self, account):
        """Validate the selected account's address using Django's reset form."""
        self.account = account
        super().__init__({"email": account.email})

    def get_users(self, email):
        """Apply Django reset eligibility to the exact authorized account."""
        if self.account.is_active and self.account.has_usable_password():
            yield self.account


def deliver_password_reset(request, form):
    """Use the standard Bahasha email and Django's token generator."""
    form.save(request=request, use_https=request.is_secure(),
              email_template_name="users/password_reset_email.txt",
              subject_template_name="users/password_reset_subject.txt")


@transaction.atomic
def save_own_profile(request, form):
    """Save the signed-in user's profile and record a change of email."""
    user = form.save()
    if form.email_changed:
        create_audit_log(user=user, church=user.church, action="PROFILE_UPDATED",
                         description="Member changed the email address on their account.",
                         entity_type="User", entity_id=user.pk, request=request)
