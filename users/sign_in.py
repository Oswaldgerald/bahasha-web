"""Resolve web sign-in names and explain why a correct password is refused."""

from users.models import User

MEMBERSHIP_NOTICES = {
    "PENDING": (
        "Your membership is still waiting for approval. "
        "Contact your church office to have it approved, then sign in again."
    ),
    "REJECTED": (
        "Your registration was not approved. "
        "Contact your church office, or register again with the same phone number."
    ),
}


def stored_username(typed):
    """Ignore capitals, unless they are needed to tell older accounts apart."""
    matches = list(User.objects.filter(username__iexact=typed).values_list("username", flat=True)[:2])
    return matches[0] if len(matches) == 1 else typed


def membership_notice(username, password):
    """Explain an unapproved membership only to someone with its correct password."""
    account = User.objects.select_related("member_profile").filter(
        username=username, is_active=False, member_profile__approval_status__in=MEMBERSHIP_NOTICES,
    ).first()
    if account is None:
        # Hash anyway so response time does not reveal which accounts are unapproved.
        User().set_password(password)
        return None
    if not account.check_password(password):
        return None
    return MEMBERSHIP_NOTICES[account.member_profile.approval_status]
