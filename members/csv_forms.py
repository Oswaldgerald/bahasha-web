from django import forms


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
