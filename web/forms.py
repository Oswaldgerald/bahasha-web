from django import forms
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from churches.models import Church
from jumuiya.models import Jumuiya
from financial_years.models import FinancialYear
from contribution_weeks.models import ContributionWeek
from contribution_weeks.querysets import current_week_first
from annual_targets.models import MemberAnnualTarget
from contributions.models import Contribution
from contributions.services import refresh_target
from excel_uploads.models import ExcelUpload
from notifications.models import Notification
from users.models import User
from web.access import inherit_church_field, scope_queryset_to_church


# Jumuiya Management Forms


class JumuiyaForm(forms.ModelForm):
    """Edit a Jumuiya with church choices scoped to the requesting user."""

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope church choices for the requesting user."""

        super().__init__(*args, **kwargs)
        scope_church_field(self, request_user)

    class Meta:
        model = Jumuiya
        fields = [
            "church",
            "name",
            "description",
            "leader_name",
            "is_active",
        ]

        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
        }


class FinancialYearForm(forms.ModelForm):
    """Edit financial years using only churches visible to the requester."""

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope financial-year church choices for the requesting user."""

        super().__init__(*args, **kwargs)
        scope_church_field(self, request_user)

    def clean(self):
        """Require an ordered date range."""
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "End date must be on or after the start date.")
        return data

    class Meta:
        model = FinancialYear
        fields = [
            "church",
            "year",
            "start_date",
            "end_date",
            "is_active",
        ]

        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
        }


class ContributionWeekForm(forms.ModelForm):
    """Edit one contribution week with scoped church and year choices."""

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope church and financial-year choices consistently."""

        super().__init__(*args, **kwargs)
        scope_church_field(self, request_user)
        scope_related_field(self, "financial_year", request_user)

    def clean(self):
        """Keep a week within its church and financial year with a valid state."""
        data = super().clean()
        church, year, sunday = data.get("church"), data.get("financial_year"), data.get("sunday_date")
        if church and year and year.church_id != church.pk:
            self.add_error("financial_year", "Financial year must belong to the selected church.")
        if sunday and (sunday.weekday() != 6 or year and not year.start_date <= sunday <= year.end_date):
            self.add_error("sunday_date", "Select a Sunday within the financial year.")
        if not data.get("week_number") and not self.has_error("week_number"):
            self.add_error("week_number", "Week number must be greater than zero.")
        if data.get("is_active") and data.get("is_closed"):
            self.add_error("is_closed", "An active week must be open.")
        return data

    class Meta:
        model = ContributionWeek
        fields = [
            "church",
            "financial_year",
            "week_number",
            "sunday_date",
            "is_active",
            "is_closed",
        ]

        widgets = {
            "sunday_date": forms.DateInput(attrs={"type": "date"}),
        }


class GenerateWeeksForm(forms.Form):
    """Collect and validate a date range used to generate weekly periods."""

    church = forms.ModelChoiceField(queryset=Church.objects.filter(is_active=True))

    financial_year = forms.ModelChoiceField(queryset=FinancialYear.objects.all())

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope the generation form's financial year choices."""

        super().__init__(*args, **kwargs)
        scope_church_field(self, request_user)
        scope_related_field(self, "financial_year", request_user)

    def clean(self):
        """Ensure the requested generation range is chronological and in-year."""

        cleaned_data = super().clean()
        church = cleaned_data.get("church")
        financial_year = cleaned_data.get("financial_year")
        if church and financial_year and financial_year.church_id != church.id:
            self.add_error(
                "financial_year",
                "Financial year must belong to the selected church.",
            )
        if financial_year and not 0 <= (financial_year.end_date - financial_year.start_date).days <= 366:
            self.add_error("financial_year", "Week generation requires a valid date range of at most 367 days.")
        return cleaned_data


class MemberAnnualTargetForm(forms.ModelForm):
    """Edit a member target with church-scoped related choices."""

    weekly_amount = forms.DecimalField(required=False, max_digits=15, decimal_places=2, min_value=0)
    confirm_weekly_amount = forms.BooleanField(required=False)

    class Meta:
        model = MemberAnnualTarget
        fields = [
            "member",
            "church",
            "financial_year",
            "category",
            "target_amount",
            "opening_amount",
        ]

    def __init__(self, *args, request_user=None, member_id=None, **kwargs):
        """Scope target relationships and prefill from an authorized member."""

        super().__init__(*args, **kwargs)
        scope_financial_form_fields(self, request_user)
        self.fields["target_amount"].validators.append(MinValueValidator(0))
        self.fields["target_amount"].widget.attrs["min"] = 0
        if self.instance.pk:
            del self.fields["weekly_amount"]
            del self.fields["confirm_weekly_amount"]
        else:
            self.fields["target_amount"].required = False
            if member_id and member_id.isascii() and member_id.isdecimal() and len(member_id) < 19:
                member = self.fields["member"].queryset.filter(pk=member_id).first()
                if member:
                    self.initial["member"] = member.pk
                    if not self.fields["church"].disabled:
                        self.initial["church"] = member.church_id

    def save(self, commit=True):
        """Derive the contributed total from the opening balance and postings."""
        target = super().save(commit=False)
        return refresh_target(target) if commit else target

    def pledge_preview_periods(self):
        """Map each selectable financial year to its Sunday count."""
        return {
            str(year.pk): self.sunday_count(year)
            for year in self.fields["financial_year"].queryset
        }

    @staticmethod
    def sunday_count(year):
        """Count Sundays within the financial year, including both endpoints."""
        days = (year.end_date - year.start_date).days
        first_sunday = (6 - year.start_date.weekday()) % 7
        return max(0, (days - first_sunday) // 7 + 1)

    def clean(self):
        """Validate pledge entry and convert a confirmed weekly amount."""
        cleaned = super().clean()
        weekly = cleaned.get("weekly_amount")
        annual = cleaned.get("target_amount")
        if weekly is None:
            if annual is None and not self.has_error("target_amount") and not self.has_error("weekly_amount"):
                self.add_error("target_amount", "Enter an annual or weekly pledge.")
            return cleaned
        if annual is not None:
            self.add_error("weekly_amount", "Enter either a weekly amount or an annual amount, not both.")
        category = cleaned.get("category")
        year = cleaned.get("financial_year")
        if not category or category.frequency != "WEEKLY":
            self.add_error("weekly_amount", "Choose a weekly contribution category.")
        if not cleaned.get("confirm_weekly_amount"):
            self.add_error("confirm_weekly_amount", "Confirm that the weekly amount should be converted to an annual target.")
        if year and not self.has_error("weekly_amount"):
            sundays = self.sunday_count(year)
            amount = weekly * sundays
            if not sundays:
                self.add_error("weekly_amount", "The financial year contains no Sundays.")
            else:
                try:
                    cleaned["target_amount"] = self.fields["target_amount"].clean(amount)
                except ValidationError:
                    self.add_error("weekly_amount", "The calculated annual amount is too large.")
        return cleaned


class ContributionForm(forms.ModelForm):
    """Edit contribution details using only authorized financial records."""

    class Meta:
        model = Contribution
        fields = [
            "church",
            "member",
            "financial_year",
            "contribution_week",
            "category",
            "amount",
            "contribution_date",
            "status",
            "remarks",
        ]

        widgets = {
            "contribution_date": forms.DateInput(attrs={"type": "date"}),
            "remarks": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope contribution relationships and apply shared widget styling."""

        super().__init__(*args, **kwargs)
        scope_financial_form_fields(self, request_user)


# Excel Upload Form
class ExcelUploadForm(forms.ModelForm):
    """Collect contribution workbook context and validate the uploaded file."""

    class Meta:
        model = ExcelUpload
        fields = [
            "church",
            "financial_year",
            "contribution_week",
            "selected_category",
            "file",
        ]
        widgets = {
            "file": forms.FileInput(
                attrs={
                    "accept": ".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "data-contribution-file-input": "true",
                }
            )
        }

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope upload context fields to records the user may manage."""

        super().__init__(*args, **kwargs)
        scope_financial_form_fields(self, request_user)

    def clean_file(self):
        """Require a supported Excel workbook within the upload size limit."""

        uploaded_file = self.cleaned_data["file"]
        if not uploaded_file.name.lower().endswith(".xlsx"):
            raise forms.ValidationError("Upload an Excel file with the .xlsx extension.")
        if uploaded_file.size > 5 * 1024 * 1024:
            raise forms.ValidationError("The contribution file must not exceed 5 MB.")
        return uploaded_file


def scope_financial_form_fields(form, request_user):
    """Scope church, period, category, and member choices consistently."""

    if "contribution_week" in form.fields:
        week_field = form.fields["contribution_week"]
        week_field.queryset = current_week_first(
            week_field.queryset.select_related("church", "financial_year")
        )

    scope_church_field(form, request_user)

    church_scoped_fields = {
        "member",
        "financial_year",
        "contribution_week",
        "category",
        "selected_category",
    }
    for field_name in church_scoped_fields.intersection(form.fields):
        scope_related_field(form, field_name, request_user)


def scope_church_field(form, request_user):
    """Apply the shared read-only workspace to forms that have a church."""

    if "church" in form.fields:
        inherit_church_field(form, request_user)


def scope_related_field(form, field_name, request_user):
    """Restrict a related model field using its church ownership path."""

    if request_user and field_name in form.fields:
        field = form.fields[field_name]
        field.queryset = scope_queryset_to_church(field.queryset, request_user)


# Church Management Form
class ChurchForm(forms.ModelForm):
    """Create or edit core church identity and location details."""

    class Meta:
        model = Church
        fields = [
            "church_code",
            "church_name",
            "parish",
            "district",
            "location",
            "is_active",
        ]


# Notification Form
class NotificationForm(forms.ModelForm):
    """Compose a notification with church choices scoped to the requester."""

    target_role = forms.ChoiceField(
        choices=[("", "All Users")] + list(User.ROLE_CHOICES), required=False
    )

    def __init__(self, *args, request_user=None, **kwargs):
        """Scope notification church choices to the requesting user."""

        super().__init__(*args, **kwargs)
        scope_church_field(self, request_user)

    class Meta:
        model = Notification
        fields = [
            "church",
            "title",
            "message",
            "notification_type",
            "target_role",
        ]

        widgets = {
            "message": forms.Textarea(attrs={"rows": 5}),
        }
