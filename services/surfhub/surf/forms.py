from django import forms
from django.core.exceptions import ValidationError

from .models import SurfSession, SurfSpot, SurfSpotCheck
from .widgets import SearchableCountryWidget

_FORM_INPUT = "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"


class CSVUploadForm(forms.Form):
    """Form for uploading Garmin CSV files."""

    CSV_TYPE_CHOICES = [
        ("activities", "Activities Summary (from Garmin Connect export)"),
    ]

    csv_type = forms.ChoiceField(
        choices=CSV_TYPE_CHOICES,
        widget=forms.RadioSelect(attrs={"class": "form-radio"}),
        initial="activities",
        help_text="Upload your Garmin Connect activities CSV export",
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

    update_existing_sessions = forms.BooleanField(
        required=False,
        initial=False,
        label="Update previously imported sessions",
        help_text="When checked, previously imported sessions will be updated with newer smartwatch data. Merging with manually logged sessions always happens automatically.",
        widget=forms.CheckboxInput(
            attrs={
                "class": "rounded border-gray-300 text-blue-600 shadow-sm focus:border-blue-500 focus:ring-blue-500"
            }
        ),
    )

    def clean_csv_file(self):
        """Validate CSV file."""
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


class SurfSessionForm(forms.ModelForm):
    """Form for creating and editing surf session details."""

    class Meta:
        model = SurfSession
        fields = [
            "title",
            "datetime",
            "elapsed_time",
            "total_waves",
            "wave_size",
            "surf_condition_rating",
            "personal_rating",
            "crowd_rating",
            "comment",
            "favorite",
        ]
        widgets = {
            "title": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "Session title (optional)",
                }
            ),
            "datetime": forms.DateTimeInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "type": "datetime-local",
                    "step": "60",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "elapsed_time": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "2:30:00 (HH:MM:SS)",
                    "pattern": r"\d{1,2}:\d{2}:\d{2}",
                    "title": "Format: HH:MM:SS (e.g., 2:30:00 for 2 hours 30 minutes)",
                }
            ),
            "total_waves": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "Number of waves",
                    "min": "0",
                    "step": "1",
                }
            ),
            "wave_size": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "surf_condition_rating": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "personal_rating": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "crowd_rating": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "comment": forms.Textarea(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "rows": 3,
                    "placeholder": "Add notes about this session...",
                }
            ),
            "favorite": forms.CheckboxInput(
                attrs={
                    "class": "rounded border-gray-300 text-blue-600 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
        }
        labels = {
            "elapsed_time": "Session duration",
            "total_waves": "Total waves caught",
            "wave_size": "Wave size",
            "surf_condition_rating": "How were the conditions?",
            "personal_rating": "How was your surf?",
            "crowd_rating": "How was the crowd?",
            "comment": "Session notes",
            "favorite": "Mark as favorite session",
        }


class SurfSpotCheckForm(forms.ModelForm):
    """Form for quick spot check observations."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["surf_condition_rating"].required = True

    class Meta:
        model = SurfSpotCheck
        fields = [
            "datetime",
            "wave_size",
            "surf_condition_rating",
            "crowd_rating",
            "comment",
        ]
        widgets = {
            "datetime": forms.DateTimeInput(
                attrs={
                    "class": _FORM_INPUT,
                    "type": "datetime-local",
                    "step": "60",
                },
                format="%Y-%m-%dT%H:%M",
            ),
            "wave_size": forms.Select(attrs={"class": _FORM_INPUT}),
            "surf_condition_rating": forms.Select(attrs={"class": _FORM_INPUT}),
            "crowd_rating": forms.Select(attrs={"class": _FORM_INPUT}),
            "comment": forms.Textarea(
                attrs={
                    "class": _FORM_INPUT,
                    "rows": 2,
                    "placeholder": "Quick notes...",
                }
            ),
        }
        labels = {
            "datetime": "When",
            "wave_size": "Wave size",
            "surf_condition_rating": "Conditions",
            "crowd_rating": "Crowd",
            "comment": "Notes",
        }


class _OwnerScopedSpotUniquenessMixin:
    """Report a duplicate of the owner's own spot as a normal form error.

    The database constraint includes ``created_by``, which is not a form field,
    so Django's model validation skips it.
    """

    def __init__(self, *args, owner=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.owner = owner

    def clean(self):
        cleaned_data = super().clean()
        owner = self.owner or self.instance.created_by
        name = cleaned_data.get("name")
        latitude = cleaned_data.get("latitude", self.instance.latitude)
        longitude = cleaned_data.get("longitude", self.instance.longitude)
        if owner is None or not name or latitude is None or longitude is None:
            return cleaned_data
        duplicates = SurfSpot.objects.filter(
            created_by=owner, name=name, latitude=latitude, longitude=longitude
        ).exclude(pk=self.instance.pk)
        if duplicates.exists():
            self.add_error(
                "name", "You already have a spot with this name at these coordinates."
            )
        return cleaned_data


class SurfSpotEditForm(_OwnerScopedSpotUniquenessMixin, forms.ModelForm):
    """Form for editing existing surf spots (excludes latitude and longitude)."""

    class Meta:
        model = SurfSpot
        fields = [
            "name",
            "region",
            "country",
            "description",
            "break_type",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "Enter spot name (e.g., Biscarrosse, Pipeline)",
                }
            ),
            "region": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "e.g., Landes, Cantabria, Basque Country",
                }
            ),
            "country": SearchableCountryWidget(),
            "description": forms.Textarea(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "rows": 3,
                    "placeholder": "Describe the surf spot, access, hazards, best conditions...",
                }
            ),
            "break_type": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
        }
        labels = {
            "name": "Spot Name",
            "region": "Region/Province",
            "country": "Country",
            "description": "Description",
            "break_type": "Break Type",
        }


class SurfSpotCreateForm(_OwnerScopedSpotUniquenessMixin, forms.ModelForm):
    """Form for creating new surf spots."""

    class Meta:
        model = SurfSpot
        fields = [
            "name",
            "latitude",
            "longitude",
            "region",
            "country",
            "description",
            "break_type",
        ]
        widgets = {
            "name": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "Enter spot name (e.g., Biscarrosse, Pipeline)",
                }
            ),
            "latitude": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "43.123456",
                }
            ),
            "longitude": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "-1.123456",
                }
            ),
            "region": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "e.g., Landes, Cantabria, Basque Country",
                }
            ),
            "country": SearchableCountryWidget(),
            "description": forms.Textarea(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "rows": 3,
                    "placeholder": "Describe the surf spot, access, hazards, best conditions...",
                }
            ),
            "break_type": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
        }
        labels = {
            "name": "Spot Name",
            "latitude": "Latitude",
            "longitude": "Longitude",
            "region": "Region/Province",
            "country": "Country",
            "description": "Description",
            "break_type": "Break Type",
        }
