from django import forms
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from churches.models import Church
from web.access import inherit_church_field

from .models import User
from .phone_numbers import country_code_field, normalize_phone_number, split_phone_number
from .profile_pictures import validate_profile_picture


class PhoneNumberFormMixin:
    """Share country-code parsing and canonical phone validation across forms."""

    phone_country_code = country_code_field()

    def _set_phone_initial(self):
        """Populate split country and local fields from the stored number."""

        if self.is_bound or not getattr(self.instance, "phone_number", ""):
            return
        code, local_number = split_phone_number(self.instance.phone_number)
        self.fields["phone_country_code"].initial = code
        self.fields["phone_number"].initial = local_number

    def clean_phone_number(self):
        """Combine split phone fields into the canonical stored representation."""

        phone_number = normalize_phone_number(
            self.cleaned_data.get("phone_country_code"),
            self.cleaned_data.get("phone_number"),
        )
        queryset = User.objects.filter(
            phone_number__in=[phone_number, phone_number.removeprefix("+")]
        )
        if getattr(self.instance, "pk", None):
            queryset = queryset.exclude(pk=self.instance.pk)
        if queryset.exists():
            raise forms.ValidationError("Phone number already exists.")
        return phone_number


class UserForm(PhoneNumberFormMixin, forms.ModelForm):
    """Edit user identity, roles, church, and account availability."""

    phone_country_code = country_code_field()
    role = forms.MultipleChoiceField(
        label="System roles", choices=User.ROLE_CHOICES,
        widget=forms.SelectMultiple(attrs={"data-search-placeholder": "Search roles"}),
    )

    def __init__(self, *args, **kwargs):
        """Initialize phone fields and limit church choices when appropriate."""

        request_user = kwargs.pop("request_user", None)
        super().__init__(*args, **kwargs)
        self._set_phone_initial()
        self.initial["role"] = list(self.instance.system_roles)
        self._original_username = self.instance.username
        self.fields["church"].queryset = Church.objects.filter(is_active=True)
        inherit_church_field(self, request_user)
        if self.fields["church"].disabled:
            self.fields["church"].required = True

    def clean_username(self):
        """Refuse a new name that differs from another only by capitals."""
        username = self.cleaned_data["username"]
        others = User.objects.filter(username__iexact=username).exclude(pk=self.instance.pk)
        if username != self._original_username and others.exists():
            raise forms.ValidationError("Username already exists.")
        return username

    def clean_role(self):
        """Keep the primary role when retained and store the other selections."""
        selected = set(self.cleaned_data["role"])
        ordered = [code for code, _ in User.ROLE_CHOICES if code in selected]
        primary = self.instance.role if self.instance.role in selected else ordered[0]
        self.instance.additional_roles = [code for code in ordered if code != primary]
        return primary

    def clean_church(self):
        """Keep a linked membership in the same church as its account."""
        church = self.cleaned_data["church"]
        member = getattr(self.instance, "member_profile", None) if self.instance.pk else None
        if member and member.church_id != getattr(church, "pk", None):
            raise forms.ValidationError("Change the church from the linked member profile.")
        return church

    class Meta:
        model = User
        fields = [
            "username",
            "full_name",
            "email",
            "phone_country_code",
            "phone_number",
            "church",
            "role",
            "is_active",
        ]


class UserCreateForm(UserForm):
    """Create a user only after both password fields pass Django validation."""

    password1 = forms.CharField(
        label="Password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "placeholder": "Create a secure password",
            }
        ),
    )
    password2 = forms.CharField(
        label="Confirm password",
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "placeholder": "Enter the password again",
            }
        ),
    )

    def clean(self):
        """Ensure password confirmation matches and meets configured policy."""

        cleaned_data = super().clean()
        password1 = cleaned_data.get("password1")
        password2 = cleaned_data.get("password2")

        if password1 and password2 and password1 != password2:
            self.add_error("password2", "The two passwords do not match.")
            return cleaned_data

        if password1:
            candidate_user = User(
                username=cleaned_data.get("username", ""),
                full_name=cleaned_data.get("full_name", ""),
                phone_number=cleaned_data.get("phone_number", ""),
            )
            try:
                validate_password(password1, user=candidate_user)
            except ValidationError as error:
                self.add_error("password1", error)

        return cleaned_data

    def save(self, commit=True):
        """Hash the validated password before saving the new account."""

        user = super().save(commit=False)
        user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
        return user


class ProfileUpdateForm(PhoneNumberFormMixin, forms.ModelForm):
    """Update the current profile and support explicit picture removal."""

    phone_country_code = country_code_field()
    remove_picture = forms.BooleanField(required=False)
    current_password = forms.CharField(
        required=False, strip=False,
        widget=forms.PasswordInput(attrs={"autocomplete": "current-password"}),
    )

    def __init__(self, *args, **kwargs):
        """Initialize profile fields, offering email changes only to members."""

        super().__init__(*args, **kwargs)
        self._original_email = self.instance.email
        if not hasattr(self.instance, "member_profile"):
            del self.fields["email"]
            del self.fields["current_password"]
        self._original_picture_name = (
            self.instance.profile_picture.name
            if self.instance and self.instance.profile_picture
            else ""
        )
        self._set_phone_initial()

    def clean_profile_picture(self):
        """Validate a newly uploaded picture or retain the current file."""

        return validate_profile_picture(
            self.cleaned_data.get("profile_picture"),
            self.instance.profile_picture,
        )

    def clean_email(self):
        """Keep the stored address when an older page does not submit one."""

        return self.cleaned_data["email"] if "email" in self.data else self._original_email

    @property
    def email_changed(self):
        """Report whether a valid submission replaces the address on file."""

        return self.cleaned_data.get("email", self._original_email) != self._original_email

    def clean(self):
        """Require the password to change where access codes and resets are sent."""

        cleaned_data = super().clean()
        password = cleaned_data.get("current_password") or ""
        if self.email_changed and not self.instance.check_password(password):
            self.add_error("current_password", "Your current password is incorrect." if password
                           else "Enter your current password to change your email.")
        return cleaned_data

    def save(self, commit=True):
        """Delete a removed picture from storage before saving profile changes."""

        user = super().save(commit=False)
        remove_picture = self.cleaned_data.get("remove_picture", False)
        has_new_picture = "profile_picture" in self.files
        if remove_picture:
            user.profile_picture = None

        if commit:
            user.save()
            if self._original_picture_name and (remove_picture or has_new_picture):
                storage = self.instance._meta.get_field("profile_picture").storage
                if self._original_picture_name != user.profile_picture.name:
                    storage.delete(self._original_picture_name)
        return user

    class Meta:
        model = User
        fields = [
            "profile_picture",
            "full_name",
            "phone_country_code",
            "phone_number",
            "email",
        ]
        widgets = {
            "profile_picture": forms.FileInput(
                attrs={
                    "accept": "image/jpeg,image/png,image/webp",
                    "class": "profile-file-input",
                }
            ),
        }
