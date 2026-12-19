"""Transactional contribution persistence and annual-target synchronization."""

from decimal import Decimal
from uuid import uuid4

from django.db import transaction
from django.db.models import Sum

from annual_targets.models import MemberAnnualTarget

from .models import Contribution


def save_manual_contribution(form, user, previous_key=None):
    """Assign manual-entry metadata and save through target synchronization."""
    contribution = form.save(commit=False)
    if contribution._state.adding:
        contribution.reference_number = f"MANUAL-{uuid4().hex[:10].upper()}"
        contribution.source = "MANUAL_ENTRY"
        contribution.posted_by = user
    return save_contribution(contribution, previous_key)


def contribution_target_key(contribution):
    """Identify the single annual target affected by a contribution."""

    return (
        contribution.member_id,
        contribution.church_id,
        contribution.financial_year_id,
        contribution.category_id,
    )


def posted_total(target):
    """Sum the posted contributions that count towards one annual target."""

    return Contribution.objects.filter(
        member_id=target.member_id,
        church_id=target.church_id,
        financial_year_id=target.financial_year_id,
        category_id=target.category_id,
        status="POSTED",
    ).aggregate(total=Sum("amount", default=Decimal("0.00")))["total"]


def refresh_target(target):
    """Save a target whose total is its opening balance plus posted contributions."""

    target.contributed_amount = target.opening_amount + posted_total(target)
    target.save()
    return target


def recalculate_target(key):
    """Lock and refresh the annual target affected by a contribution, if any."""

    member_id, church_id, financial_year_id, category_id = key
    target = MemberAnnualTarget.objects.select_for_update().filter(
        member_id=member_id,
        church_id=church_id,
        financial_year_id=financial_year_id,
        category_id=category_id,
    ).first()

    if target:
        refresh_target(target)


@transaction.atomic
def save_contributions(contributions, previous_target_keys=()):
    """Validate and save a batch, then refresh every affected annual target."""

    affected_targets = set(previous_target_keys)
    saved_contributions = []

    for contribution in contributions:
        if contribution.member_id:
            contribution.bahasha_number = contribution.member.bahasha_number

        contribution.full_clean()
        contribution.save()
        affected_targets.add(contribution_target_key(contribution))
        saved_contributions.append(contribution)

    for key in affected_targets:
        recalculate_target(key)

    return saved_contributions


def save_contribution(contribution, previous_target_key=None):
    """Save one contribution through the shared batch transaction path."""

    previous_keys = [previous_target_key] if previous_target_key else []
    return save_contributions([contribution], previous_keys)[0]
