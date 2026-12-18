from django import forms

from categories.models import ContributionCategory
from contribution_weeks.models import ContributionWeek
from contribution_weeks.querysets import current_week_first
from financial_years.models import FinancialYear
from web.access import scope_queryset_to_church

from .models import Contribution


class ContributionFilterForm(forms.Form):
    """Collect contribution-list filters using church-scoped choices."""

    q = forms.CharField(
        required=False,
        widget=forms.SearchInput(
            attrs={
                "autocomplete": "off",
                "placeholder": "Search member, Bahasha, or reference",
            }
        ),
    )
    financial_year = forms.ModelChoiceField(
        queryset=FinancialYear.objects.none(),
        required=False,
        empty_label="All financial years",
    )
    contribution_week = forms.ModelChoiceField(
        queryset=ContributionWeek.objects.none(),
        required=False,
        empty_label="All contribution weeks",
    )
    category = forms.ModelChoiceField(
        queryset=ContributionCategory.objects.none(),
        required=False,
        empty_label="All categories",
    )
    status = forms.ChoiceField(
        required=False,
        choices=[("", "All statuses"), *Contribution.STATUS_CHOICES],
    )

    def __init__(self, *args, request_user=None, **kwargs):
        """Limit filter options to records visible to the requesting user."""

        super().__init__(*args, **kwargs)

        years = FinancialYear.objects.select_related("church").order_by("-year")
        weeks = current_week_first(
            ContributionWeek.objects.select_related(
                "church",
                "financial_year",
            )
        )
        categories = ContributionCategory.objects.select_related("church").order_by(
            "display_order",
            "name",
        )

        if request_user:
            years = scope_queryset_to_church(years, request_user)
            weeks = scope_queryset_to_church(weeks, request_user)
            categories = scope_queryset_to_church(categories, request_user)

        financial_year_id = (
            self.data.get("financial_year") if self.is_bound else None
        )
        if financial_year_id and str(financial_year_id).isascii() and str(financial_year_id).isdecimal() and len(str(financial_year_id)) < 19:
            weeks = weeks.filter(financial_year_id=financial_year_id)

        self.fields["financial_year"].queryset = years
        self.fields["contribution_week"].queryset = weeks
        self.fields["category"].queryset = categories

        searchable_fields = {
            "financial_year": "Search financial years",
            "contribution_week": "Search week or date",
            "category": "Search categories",
            "status": "Search statuses",
        }
        for field_name, placeholder in searchable_fields.items():
            self.fields[field_name].widget.attrs.update(
                {
                    "data-searchable": "true",
                    "data-search-placeholder": placeholder,
                }
            )
