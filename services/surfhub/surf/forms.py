from django import forms
from django.core.exceptions import ValidationError


class CSVUploadForm(forms.Form):
    """Form for uploading Garmin CSV files"""

    CSV_TYPE_CHOICES = [
        ("activities", "Activities Summary (from Garmin Connect export)"),
        ("detailed", "Detailed Activity (individual waves)"),
    ]

    csv_type = forms.ChoiceField(
        choices=CSV_TYPE_CHOICES,
        widget=forms.RadioSelect(attrs={"class": "form-radio"}),
        initial="activities",
        help_text="Select the type of CSV file you're uploading",
    )

    csv_file = forms.FileField(
        help_text="Select your Garmin CSV file",
        widget=forms.FileInput(
            attrs={
                "class": "block w-full text-sm text-gray-500 file:mr-4 file:py-2 file:px-4 file:rounded-full file:border-0 file:text-sm file:font-semibold file:bg-blue-50 file:text-blue-700 hover:file:bg-blue-100",
                "accept": ".csv",
            }
        ),
    )

    def clean_csv_file(self):
        """Validate CSV file"""
        file = self.cleaned_data["csv_file"]

        # Check file extension
        if not file.name.lower().endswith(".csv"):
            raise ValidationError("Please upload a CSV file.")

        # Check file size (max 5MB)
        if file.size > 5 * 1024 * 1024:
            raise ValidationError("File size must be less than 5MB.")

        # Try to read file content
        try:
            file.seek(0)
            content = file.read().decode("utf-8")
            file.seek(0)  # Reset file pointer

            # Basic CSV validation
            if not content.strip():
                raise ValidationError("CSV file is empty.")

            # Check for common CSV indicators
            if "," not in content and ";" not in content:
                raise ValidationError("File doesn't appear to be a valid CSV.")

        except UnicodeDecodeError as e:
            raise ValidationError("File must be a valid UTF-8 text file.") from e

        return file
