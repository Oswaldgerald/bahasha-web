from django import forms
from web.access import inherit_church_field

from .models import Church, ChurchGroup


class ChurchWorkspaceForm(forms.Form):
    """Select an active church or restore the system-wide view."""

    church = forms.ModelChoiceField(
        queryset=Church.objects.filter(is_active=True),
        required=False,
        empty_label="All churches",
    )


class ChurchGroupForm(forms.ModelForm):
    """Create or edit a ministry group within an authorized church."""

    class Meta:
        model = ChurchGroup
        fields = ["church", "name", "kind", "description", "is_active"]
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        """Accept the requesting user and scope available church choices."""

        request_user = kwargs.pop("request_user", None)
        super().__init__(*args, **kwargs)

        churches = Church.objects.filter(is_active=True)
        if self.instance.pk:
            churches = Church.objects.filter(pk=self.instance.church_id)
            self.fields["church"].disabled = True
        self.fields["church"].queryset = churches
        inherit_church_field(self, request_user)

    def clean_name(self):
        """Enforce a case-insensitive group name unique within the church."""

        name = self.cleaned_data["name"].strip()
        church = self.cleaned_data.get("church")
        groups = ChurchGroup.objects.filter(church=church, name__iexact=name)
        if self.instance.pk:
            groups = groups.exclude(pk=self.instance.pk)
        if groups.exists():
            raise forms.ValidationError("This church group already exists.")
        return name
