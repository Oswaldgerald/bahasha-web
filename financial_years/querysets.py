def reporting_years(years):
    """Select each church's latest active year from a scoped queryset."""

    return (
        years.filter(is_active=True)
        .order_by("church_id", "-year")
        .distinct("church_id")
    )
