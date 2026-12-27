from django import forms
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.utils.functional import cached_property

from churches.models import ChurchGroup
from jumuiya.models import Jumuiya
from users.models import User
from users.phone_numbers import normalize_phone_number

from .forms import PROFILE_FIELDS, MemberCreateForm
from .resubmission import find_rejected_application, resubmit_application
from .services import register_member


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
            "profile_picture", "church_groups",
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
        church_ids = list(self.fields["church"].queryset.values_list("pk", flat=True)[:2])
        self.has_active_church = bool(church_ids)
        if len(church_ids) == 1:
            self.initial["church"] = church_ids[0]
            self.fields["church"].disabled = True
            self.fields["church"].empty_label = None
            self.fields["jumuiya"].queryset = Jumuiya.objects.filter(church_id=church_ids[0], is_active=True)
            self.fields["church_groups"].queryset = ChurchGroup.objects.filter(church_id=church_ids[0], is_active=True)

    @cached_property
    def rejected_application(self):
        """Find the rejected application that this phone number may replace."""
        try:
            phone_number = normalize_phone_number(
                self.data.get("phone_country_code"), self.data.get("phone_number"),
            )
        except forms.ValidationError:
            return None
        return find_rejected_application(phone_number)

    def _own_user_id(self):
        """Let a rejected applicant keep their earlier username and phone number."""
        previous = self.rejected_application
        return previous.user_id if previous else None

    def clean_profile_picture(self):
        """Use the verified image type for the public upload's stored extension."""
        picture = super().clean_profile_picture()
        if picture:
            picture.name = f"profile.{picture.image.format.lower()}"
        return picture

    def clean(self):
        """Validate the password and ignore groups without a volunteering Yes."""
        cleaned = super().clean()
        if not cleaned.get("volunteer_interest"):
            cleaned["church_groups"] = ChurchGroup.objects.none()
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

    def save(self, *, resubmission_grant=None):
        """Submit a new application, or resubmit one that was rejected."""
        if self.rejected_application:
            return resubmit_application(self.rejected_application.pk, self.cleaned_data,
                                        profile=self.profile_data(), grant=resubmission_grant)
        return register_member(self.cleaned_data, profile=self.profile_data())
