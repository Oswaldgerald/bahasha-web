from dataclasses import dataclass

from django.urls import reverse
from ninja import Schema

from web.access import CHURCH_ADMIN_ROLES, FINANCE_MANAGEMENT_ROLES, MEMBER_MANAGEMENT_ROLES


class MissingSetup(Schema):
    """Explain an empty choice list and where the missing record is created."""

    message: str
    action: str
    url: str | None


@dataclass(frozen=True)
class Requirement:
    """Describe a record that a finance form needs before it can be saved."""

    message: str
    action: str
    route: str
    roles: frozenset[str]


REQUIREMENTS = {
    "financial_year": Requirement(
        "This church has no financial years yet.", "Add a financial year",
        "web_financial_year_create", frozenset(FINANCE_MANAGEMENT_ROLES),
    ),
    "category": Requirement(
        "This church has no contribution categories yet.", "Add a category",
        "web_category_create", frozenset(CHURCH_ADMIN_ROLES),
    ),
    "member": Requirement(
        "This church has no members yet.", "Add a member",
        "web_member_create", frozenset(MEMBER_MANAGEMENT_ROLES),
    ),
}


def missing_setup(form, actor):
    """Return a hint for each related field with nothing to choose from."""
    return {
        name: {
            "message": requirement.message, "action": requirement.action,
            "url": reverse(requirement.route)
            if actor.is_superuser or actor.system_roles & requirement.roles else None,
        }
        for name, requirement in REQUIREMENTS.items()
        if name in form.fields and not form.fields[name].queryset.exists()
    }
