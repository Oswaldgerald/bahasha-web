from datetime import timedelta

from django.db import transaction

from churches.models import Church
from contribution_weeks.models import ContributionWeek


def lock_church_periods(church_id):
    """Serialize staff changes to contribution periods for one church."""
    return Church.objects.select_for_update().get(pk=church_id)


@transaction.atomic
def generate_weeks(church, financial_year):
    """Generate missing Sunday periods without changing existing dates."""
    lock_church_periods(church.pk)
    current = financial_year.start_date
    first = (6 - current.weekday()) % 7
    days = (financial_year.end_date - current).days
    count = 0
    for number, offset in enumerate(range(first, days + 1, 7), start=1):
        _, created = ContributionWeek.objects.get_or_create(
            church=church, financial_year=financial_year, week_number=number,
            defaults={"sunday_date": current + timedelta(days=offset)},
        )
        count += int(created)
    return count


def set_week_availability(week, *, active):
    """Activate and open a week, or close and deactivate it."""
    week.is_active = active
    week.is_closed = not active
    week.save(update_fields=["is_active", "is_closed", "updated_at"])
