from django import forms
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.db.models import Q
from django.utils import timezone

from churches.models import Church, ChurchGroup
from jumuiya.models import Jumuiya
from users.models import User
from users.phone_numbers import (
    country_code_field,
    normalize_phone_number,
    split_phone_number,
)
from users.profile_pictures import validate_profile_picture
from web.access import inherit_church_field

from .models import Member
from .services import create_member, register_member, update_member


PROFILE_FIELDS = (
    "birthplace", "baptism_date", "confirmation_date", "occupation",
    "workplace", "education", "professional_skills", "volunteer_interest",
    "date_of_birth", "is_baptized", "is_confirmed", "residence_area",
    "residence_neighborhood", "residence_street", "residence_house_number",
    "residence_directions", "participates_online_only",
)


class ChurchGroupChoiceField(forms.ModelMultipleChoiceField):
    """Display group type and indicate existing inactive memberships."""

    def label_from_instance(self, group):
        """Include the type in the searchable label."""
        suffix = "" if group.is_active else " (inactive)"
        return f"{group.get_kind_display()} - {group.name}{suffix}"


class MemberCsvUploadForm(forms.Form):
    """Validate member CSV size, extension, and content type."""

    file = forms.FileField(
        label="Member CSV file",
        widget=forms.FileInput(
            attrs={
                "accept": ".csv,text/csv",
                "data-member-csv-input": "true",
            }
        ),
        help_text=(
            "UTF-8 CSV, up to 2 MB and 5,000 member rows. "
            "Faili la CSV lenye hadi washarika 5,000."
        ),
    )

    def clean_file(self):
        """Reject missing, oversized, or non-CSV member files."""

        uploaded_file = self.cleaned_data["file"]
        if not uploaded_file.name.lower().endswith(".csv"):
            raise forms.ValidationError("Upload a file with the .csv extension.")
        if uploaded_file.size > 2 * 1024 * 1024:
            raise forms.ValidationError("The CSV file must not exceed 2 MB.")
        return uploaded_file


class MemberBaseForm(forms.Form):
    """Collect and validate linked user and member profile fields."""

    profile_picture = forms.ImageField(
        required=False,
        widget=forms.FileInput(
            attrs={
                "accept": "image/jpeg,image/png,image/webp",
                "data-member-photo-input": "true",
            }
        ),
    )
    username = forms.CharField(
        max_length=150,
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    full_name = forms.CharField(max_length=255)
    phone_country_code = country_code_field()
    phone_number = forms.CharField(
        max_length=20,
        widget=forms.TextInput(
            attrs={"inputmode": "tel", "placeholder": "712 345 678"}
        ),
    )
    email = forms.EmailField(required=False)
    church = forms.ModelChoiceField(queryset=Church.objects.filter(is_active=True))
    jumuiya = forms.ModelChoiceField(
        queryset=Jumuiya.objects.filter(is_active=True),
        required=False,
    )
    church_groups = ChurchGroupChoiceField(
        queryset=ChurchGroup.objects.none(),
        required=False,
    )
    bahasha_number = forms.CharField(max_length=100)
    gender = forms.ChoiceField(
        choices=[("", "Select Gender")] + Member.GENDER_CHOICES,
        required=False,
    )
    marital_status = forms.ChoiceField(
        choices=[("", "Select Marital Status")] + Member.MARITAL_STATUS_CHOICES,
        required=False,
    )
    demographics = forms.CharField(widget=forms.Textarea, required=False)
    date_of_birth = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    is_baptized = forms.NullBooleanField(required=False)
    is_confirmed = forms.NullBooleanField(required=False)
    birthplace = forms.CharField(max_length=120, required=False)
    baptism_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    confirmation_date = forms.DateField(required=False, widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    occupation = forms.CharField(max_length=120, required=False)
    workplace = forms.CharField(max_length=120, required=False)
    education = forms.CharField(max_length=120, required=False)
    professional_skills = forms.CharField(max_length=255, required=False)
    volunteer_interest = forms.NullBooleanField(required=False)
    residence_area = forms.CharField(max_length=120, required=False)
    residence_neighborhood = forms.CharField(max_length=120, required=False)
    residence_street = forms.CharField(max_length=120, required=False)
    residence_house_number = forms.CharField(max_length=40, required=False)
    residence_directions = forms.CharField(
        max_length=255, required=False,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Mfano: karibu na shule ya msingi"}),
    )
    participates_online_only = forms.BooleanField(required=False)
    approval_status = forms.ChoiceField(choices=Member.APPROVAL_STATUS)

    def __init__(self, *args, **kwargs):
        """Initialize linked records, phone fields, and scoped relationships."""

        self.member = kwargs.pop("member", None)
        self.request_user = kwargs.pop("request_user", None)
        super().__init__(*args, **kwargs)
        inherit_church_field(self, self.request_user)
        self._scope_relationship_fields()
        self._set_member_initial_values()

    def _selected_church_id(self):
        """Resolve the submitted or existing church used for field scoping."""

        if self.fields["church"].disabled:
            return self.initial["church"]
        church_id = self.data.get("church") if self.is_bound else None
        if church_id:
            value = str(church_id)
            if not value.isascii() or not value.isdecimal() or len(value) >= 19:
                return None
        if not church_id and self.member:
            church_id = self.member.church_id
        return church_id

    def _scope_relationship_fields(self):
        """Restrict church, Jumuiya, and group choices to authorized records."""

        church_queryset = self.fields["church"].queryset
        self.fields["church"].widget.attrs["data-member-church"] = "true"
        self.fields["jumuiya"].widget.attrs["data-member-jumuiya"] = "true"
        self.fields["church_groups"].widget.attrs["data-member-groups"] = "true"

        church_id = self._selected_church_id()
        if church_id:
            self.fields["jumuiya"].queryset = Jumuiya.objects.filter(
                church_id=church_id,
                church_id__in=church_queryset.values("pk"),
                is_active=True,
            )
        elif not self.request_user:
            self.fields["jumuiya"].queryset = Jumuiya.objects.filter(is_active=True)
        else:
            self.fields["jumuiya"].queryset = Jumuiya.objects.none()

        allowed_groups = Q(is_active=True)
        if self.member:
            allowed_groups |= Q(pk__in=self.member.church_groups.values("pk"))
        self.fields["church_groups"].queryset = ChurchGroup.objects.filter(
            allowed_groups, church_id__in=church_queryset.values("pk")
        ).filter(church_id=church_id).order_by("kind", "name", "pk")

    def _set_member_initial_values(self):
        """Populate edit-form values from the linked user and member records."""

        if not self.member:
            return

        self.fields["username"].initial = self.member.user.username
        self.fields["full_name"].initial = self.member.user.full_name
        phone_code, local_number = split_phone_number(self.member.user.phone_number)
        self.fields["phone_country_code"].initial = phone_code
        self.fields["phone_number"].initial = local_number
        self.fields["email"].initial = self.member.user.email
        self.fields["church"].initial = self.member.church
        self.fields["jumuiya"].initial = self.member.jumuiya
        self.fields["church_groups"].initial = self.member.church_groups.all()
        self.fields["bahasha_number"].initial = self.member.bahasha_number
        self.fields["gender"].initial = self.member.gender
        self.fields["marital_status"].initial = self.member.marital_status
        self.fields["demographics"].initial = self.member.demographics
        self.fields["approval_status"].initial = self.member.approval_status
        for name in PROFILE_FIELDS:
            self.fields[name].initial = getattr(self.member, name)

    def clean_date_of_birth(self):
        """Reject an optional birth date later than today."""
        date_of_birth = self.cleaned_data["date_of_birth"]
        if date_of_birth and date_of_birth > timezone.localdate():
            raise forms.ValidationError("Date of birth cannot be in the future.")
        return date_of_birth

    def profile_data(self):
        """Return only the optional details managed by the profile editor."""
        return {name: self.cleaned_data[name] for name in PROFILE_FIELDS}

    def clean_username(self):
        """Require a username unique outside the member currently being edited."""

        username = self.cleaned_data["username"].strip()
        queryset = User.objects.filter(username__iexact=username)
        if self.member:
            queryset = queryset.exclude(id=self.member.user_id)
        if queryset.exists():
            raise forms.ValidationError("Username already exists.")
        return username

    def clean_phone_number(self):
        """Normalize and enforce uniqueness of the member's phone number."""

        phone_number = normalize_phone_number(
            self.cleaned_data.get("phone_country_code"),
            self.cleaned_data.get("phone_number"),
        )
        queryset = User.objects.filter(
            phone_number__in=[phone_number, phone_number.removeprefix("+")]
        )
        if self.member:
            queryset = queryset.exclude(id=self.member.user_id)
        if queryset.exists():
            raise forms.ValidationError("Phone number already exists.")
        return phone_number

    def clean_profile_picture(self):
        """Validate an uploaded member photo against shared image rules."""

        current_picture = self.member.user.profile_picture if self.member else None
        return validate_profile_picture(
            self.cleaned_data.get("profile_picture"),
            current_picture,
        )

    def clean_bahasha_number(self):
        """Require a Bahasha number unique outside the current member."""

        bahasha_number = self.cleaned_data["bahasha_number"].strip().upper()
        queryset = Member.objects.filter(bahasha_number__iexact=bahasha_number)
        if self.member:
            queryset = queryset.exclude(id=self.member.id)
        if queryset.exists():
            raise forms.ValidationError("Bahasha number already exists.")
        return bahasha_number

    def clean(self):
        """Validate cross-field church relationships after individual fields."""

        cleaned_data = super().clean()
        today = timezone.localdate()
        for date_field, status_field in (
            ("baptism_date", "is_baptized"), ("confirmation_date", "is_confirmed")
        ):
            event_date = cleaned_data.get(date_field)
            if not event_date:
                continue
            if event_date > today:
                self.add_error(date_field, "The date cannot be in the future.")
            elif cleaned_data.get("date_of_birth") and event_date < cleaned_data["date_of_birth"]:
                self.add_error(date_field, "The date cannot be before the date of birth.")
            elif cleaned_data.get(status_field) is False:
                self.add_error(date_field, "Remove this date or change the answer to Yes.")
        church = cleaned_data.get("church")
        jumuiya = cleaned_data.get("jumuiya")
        church_groups = cleaned_data.get("church_groups")

        if church and jumuiya and jumuiya.church_id != church.id:
            self.add_error("jumuiya", "Jumuiya must belong to the selected church.")
        if church and church_groups:
            invalid_groups = church_groups.exclude(church=church)
            if invalid_groups.exists():
                self.add_error(
                    "church_groups",
                    "All church groups must belong to the selected church.",
                )
        return cleaned_data


class MemberCreateForm(MemberBaseForm):
    """Create a member with a required initial password."""

    password = forms.CharField(
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"})
    )
    approval_status = forms.ChoiceField(
        choices=Member.APPROVAL_STATUS,
        initial="APPROVED",
    )

    def clean_password(self):
        """Apply Django password policy using the pending linked user."""

        password = self.cleaned_data["password"]
        validate_password(password)
        return password

    def save(self):
        """Delegate linked-record creation to the transactional member service."""

        return create_member(self.cleaned_data, profile=self.profile_data())


class MemberEditForm(MemberBaseForm):
    """Edit an existing member without exposing password management."""

    remove_picture = forms.BooleanField(required=False)
    is_active = forms.BooleanField(required=False)

    def _set_member_initial_values(self):
        """Extend base edit values with the member's active state."""

        super()._set_member_initial_values()
        if self.member:
            self.fields["is_active"].initial = self.member.is_active

    def save(self):
        """Delegate linked-record updates to the transactional member service."""

        return update_member(self.member, self.cleaned_data, profile=self.profile_data())


class MemberRegistrationForm(MemberCreateForm):
    """Accept only applicant-editable fields for public member registration."""

    password_confirmation = forms.CharField(
        strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
    )

    def __init__(self, *args, **kwargs):
        """Remove staff-only fields and default to the only active church."""
        super().__init__(*args, **kwargs)
        public_fields = {
            "church", "jumuiya", "full_name", "phone_country_code", "phone_number", "email",
            "username", "password", "password_confirmation", "gender", "marital_status",
            "profile_picture",
            *PROFILE_FIELDS,
        }
        for name in self.fields.keys() - public_fields:
            del self.fields[name]
        self.fields["password"].strip = False
        self.fields["username"].validators.append(UnicodeUsernameValidator())
        search_hints = {
            "church": "Search churches / Tafuta kanisa",
            "phone_country_code": "Search country or code / Tafuta nchi au msimbo",
        }
        for name, field in self.fields.items():
            if not isinstance(field.widget, forms.Select):
                continue
            field.widget.attrs.update({
                "data-search-placeholder": search_hints.get(name, "Search / Tafuta"),
                "data-no-results": "No matches / Hakuna matokeo",
                "data-label-id": f"{self[name].id_for_label}_label",
            })
        self.fields["church"].empty_label = "Choose a church / Chagua kanisa"
        self.fields["jumuiya"].empty_label = "Choose Jumuiya / Chagua jumuiya"
        for name in ("is_baptized", "is_confirmed", "volunteer_interest"):
            self.fields[name].widget.choices = [
                ("unknown", "Not specified / Haijabainishwa"),
                ("true", "Yes / Ndiyo"),
                ("false", "No / Hapana"),
            ]
        church_ids = list(self.fields["church"].queryset.values_list("pk", flat=True)[:2])
        self.has_active_church = bool(church_ids)
        if len(church_ids) == 1:
            self.initial["church"] = church_ids[0]
            self.fields["church"].disabled = True
            self.fields["church"].empty_label = None
            self.fields["jumuiya"].queryset = Jumuiya.objects.filter(church_id=church_ids[0], is_active=True)

    def clean_profile_picture(self):
        """Use the verified image type for the public upload's stored extension."""
        picture = super().clean_profile_picture()
        if picture:
            picture.name = f"profile.{picture.image.format.lower()}"
        return picture

    def clean(self):
        """Validate confirmation and password similarity to the applicant."""
        cleaned = super().clean()
        password = cleaned.get("password")
        confirmation = cleaned.get("password_confirmation")
        if password and confirmation and password != confirmation:
            self.add_error("password_confirmation", "Passwords do not match. Manenosiri hayafanani.")
        if password:
            applicant = User(**{
                name: cleaned.get(name, "")
                for name in ("username", "full_name", "email", "phone_number")
            })
            try:
                validate_password(password, user=applicant)
            except forms.ValidationError as error:
                self.add_error("password", error)
        return cleaned

    def save(self):
        """Send a validated application through the pending-registration service."""
        return register_member(self.cleaned_data, profile=self.profile_data())
