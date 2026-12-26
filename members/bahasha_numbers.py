import re

from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import IntegerField, Max
from django.db.models.functions import Cast

from .models import Member


# Change this one value to allow longer new numbers. Existing numbers are never rewritten.
MAX_DIGITS = 5
HIGHEST_NUMBER = 10**MAX_DIGITS - 1
# Spreadsheets drop leading zeros, so 042 would not match its own contribution rows.
NUMBER_PATTERN = rf"^[1-9][0-9]{{0,{MAX_DIGITS - 1}}}$"


def validate_new_number(number):
    """Reject a newly assigned number that is not short and numeric."""
    if not re.fullmatch(NUMBER_PATTERN, number):
        raise ValidationError(
            f"Use a number of up to {MAX_DIGITS} digits that does not start with 0."
        )


def next_number():
    """Return the next free number, holding a lock until the transaction ends."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtext('members.bahasha_number'))")
    numbered = Member.objects.filter(bahasha_number__regex=NUMBER_PATTERN)
    highest = numbered.aggregate(
        value=Max(Cast("bahasha_number", IntegerField()))
    )["value"] or 0
    if highest < HIGHEST_NUMBER:
        return str(highest + 1)
    return _lowest_gap(set(numbered.values_list("bahasha_number", flat=True)))


def _lowest_gap(taken):
    """Reuse the lowest unused number once the highest one is assigned."""
    for number in range(1, HIGHEST_NUMBER + 1):
        if str(number) not in taken:
            return str(number)
    raise ValidationError({
        "bahasha_number": f"Every Bahasha number of up to {MAX_DIGITS} digits is in use."
    })
