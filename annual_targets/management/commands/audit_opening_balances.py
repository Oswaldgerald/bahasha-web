from django.core.management.base import BaseCommand

from annual_targets.models import MemberAnnualTarget
from contributions.services import posted_total


class Command(BaseCommand):
    """List targets whose recorded total is not explained by their ledger."""

    help = (
        "Read-only: list annual targets whose contributed amount differs from "
        "their opening balance plus posted contributions."
    )

    def handle(self, *args, **options):
        """Print each unexplained difference without changing any record."""

        targets = MemberAnnualTarget.objects.select_related("financial_year").order_by("pk")
        differences = [line for line in map(self.describe, targets.iterator()) if line]
        for line in differences:
            self.stdout.write(line)
        self.stdout.write(f"{len(differences)} annual targets need review.")

    @staticmethod
    def describe(target):
        """Return a review line for a mismatched target, or None."""

        posted = posted_total(target)
        unexplained = target.contributed_amount - target.opening_amount - posted
        if not unexplained:
            return None
        return (
            f"target={target.pk} church={target.church_id} year={target.financial_year.year} "
            f"recorded={target.contributed_amount} opening={target.opening_amount} "
            f"posted={posted} unexplained={unexplained}"
        )
