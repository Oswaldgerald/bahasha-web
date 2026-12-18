from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.contrib.sites.shortcuts import get_current_site
from django.core.mail import EmailMessage
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode


def can_set_up_account(account):
    """Allow onboarding only for active, approved members without a password."""
    if (not account.is_active or not account.email or account.has_usable_password()
            or account.is_staff or account.is_superuser or account.system_roles != {"MEMBER"}):
        return False
    member = getattr(account, "member_profile", None)
    return bool(member and member.is_active and member.approval_status == "APPROVED"
                and member.church_id == account.church_id and member.church.is_active)


class AccountSetupTokenGenerator(PasswordResetTokenGenerator):
    """Issue first-password links that cannot be used as ordinary reset links."""

    key_salt = "bahasha.users.AccountSetupTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        """Bind the setup link to the current church as well as Django's account state."""
        return f"{super()._make_hash_value(user, timestamp)}:{user.church_id}"

    def check_token(self, user, token):
        """Recheck membership eligibility whenever a link is redeemed."""
        return bool(user and token and super().check_token(user, token) and can_set_up_account(user))


setup_tokens = AccountSetupTokenGenerator()


def send_account_setup(request, account):
    """Send a first-password link and sign-in username to exactly one address."""
    path = reverse("account_setup_confirm", kwargs={
        "uidb64": urlsafe_base64_encode(force_bytes(account.pk)), "token": setup_tokens.make_token(account),
    })
    site = get_current_site(request)
    protocol = "https" if request.is_secure() else "http"
    body = render_to_string("users/account_setup_email.txt", {
        "account": account, "setup_url": f"{protocol}://{site.domain}{path}",
    })
    return EmailMessage("Set up your Bahasha account", body, to=[account.email]).send()
