from django import forms
from django.core.exceptions import ValidationError

from .models import SurfSession, SurfSpot
from .widgets import SearchableCountryWidget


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
        label="Update existing sessions if Garmin data differs",
        help_text="When checked, sessions with the same spot and date will be updated with new Garmin data (session time, distance, waves, etc.). Your ratings and comments will be preserved.",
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


class SurfSpotEditForm(forms.ModelForm):
    """Form for editing existing surf spots (excludes latitude and longitude)."""

    class Meta:
        model = SurfSpot
        fields = [
            "name",
            "region",
            "country",
            "description",
            "break_type",
            "best_sea_level_min",
            "best_sea_level_max",
            "best_sea_level_any",
            "best_tide",
            "best_swell_direction_min",
            "best_swell_direction_max",
            "best_swell_size_min",
            "best_swell_size_max",
            "best_swell_wave_period_min",
            "best_swell_wave_period_max",
            "best_wind_direction_min",
            "best_wind_direction_max",
            "best_wind_speed_min",
            "best_wind_speed_max",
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
            "best_sea_level_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "0.5",
                    "step": "0.1",
                }
            ),
            "best_sea_level_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "2.0",
                    "step": "0.1",
                }
            ),
            "best_sea_level_any": forms.CheckboxInput(
                attrs={
                    "class": "rounded border-gray-300 text-blue-600 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "best_tide": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "best_swell_direction_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "270",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_swell_direction_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "315",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_swell_size_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "1.0",
                    "min": "0",
                    "step": "0.1",
                }
            ),
            "best_swell_size_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "2.5",
                    "min": "0",
                    "step": "0.1",
                }
            ),
            "best_swell_wave_period_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "8",
                    "min": "0",
                    "step": "1",
                }
            ),
            "best_swell_wave_period_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "18",
                    "min": "0",
                    "step": "1",
                }
            ),
            "best_wind_direction_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "180",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_wind_direction_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "225",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_wind_speed_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "0",
                    "min": "0",
                    "step": "1",
                }
            ),
            "best_wind_speed_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "15",
                    "min": "0",
                    "step": "1",
                }
            ),
        }
        labels = {
            "name": "Spot Name",
            "region": "Region/Province",
            "country": "Country",
            "description": "Description",
            "break_type": "Break Type",
            "best_sea_level_min": "Min Sea Level (meters)",
            "best_sea_level_max": "Max Sea Level (meters)",
            "best_sea_level_any": "Works at any sea level",
            "best_tide": "Best Tide Conditions",
            "best_swell_direction_min": "Min Swell Direction (degrees)",
            "best_swell_direction_max": "Max Swell Direction (degrees)",
            "best_swell_size_min": "Min Swell Size (meters)",
            "best_swell_size_max": "Max Swell Size (meters)",
            "best_swell_wave_period_min": "Min Swell Period (seconds)",
            "best_swell_wave_period_max": "Max Swell Period (seconds)",
            "best_wind_direction_min": "Min Wind Direction (degrees)",
            "best_wind_direction_max": "Max Wind Direction (degrees)",
            "best_wind_speed_min": "Min Wind Speed (km/h)",
            "best_wind_speed_max": "Max Wind Speed (km/h)",
        }


class SurfSpotCreateForm(forms.ModelForm):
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
            "best_sea_level_min",
            "best_sea_level_max",
            "best_sea_level_any",
            "best_tide",
            "best_swell_direction_min",
            "best_swell_direction_max",
            "best_swell_size_min",
            "best_swell_size_max",
            "best_swell_wave_period_min",
            "best_swell_wave_period_max",
            "best_wind_direction_min",
            "best_wind_direction_max",
            "best_wind_speed_min",
            "best_wind_speed_max",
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
                    "inputmode": "decimal",
                }
            ),
            "longitude": forms.TextInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "-1.123456",
                    "inputmode": "decimal",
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
            "best_sea_level_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "0.5",
                    "step": "0.1",
                }
            ),
            "best_sea_level_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "2.0",
                    "step": "0.1",
                }
            ),
            "best_sea_level_any": forms.CheckboxInput(
                attrs={
                    "class": "rounded border-gray-300 text-blue-600 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "best_tide": forms.Select(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
                }
            ),
            "best_swell_direction_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "270",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_swell_direction_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "315",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_swell_size_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "1.0",
                    "min": "0",
                    "step": "0.1",
                }
            ),
            "best_swell_size_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "2.5",
                    "min": "0",
                    "step": "0.1",
                }
            ),
            "best_swell_wave_period_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "8",
                    "min": "0",
                    "step": "1",
                }
            ),
            "best_swell_wave_period_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "18",
                    "min": "0",
                    "step": "1",
                }
            ),
            "best_wind_direction_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "180",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_wind_direction_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "225",
                    "min": "0",
                    "max": "360",
                    "step": "1",
                }
            ),
            "best_wind_speed_min": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "0",
                    "min": "0",
                    "step": "1",
                }
            ),
            "best_wind_speed_max": forms.NumberInput(
                attrs={
                    "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500",
                    "placeholder": "15",
                    "min": "0",
                    "step": "1",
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
            "best_sea_level_min": "Min Sea Level (meters)",
            "best_sea_level_max": "Max Sea Level (meters)",
            "best_sea_level_any": "Works at any sea level",
            "best_tide": "Best Tide Conditions",
            "best_swell_direction_min": "Min Swell Direction (degrees)",
            "best_swell_direction_max": "Max Swell Direction (degrees)",
            "best_swell_size_min": "Min Swell Size (meters)",
            "best_swell_size_max": "Max Swell Size (meters)",
            "best_swell_wave_period_min": "Min Swell Period (seconds)",
            "best_swell_wave_period_max": "Max Swell Period (seconds)",
            "best_wind_direction_min": "Min Wind Direction (degrees)",
            "best_wind_direction_max": "Max Wind Direction (degrees)",
            "best_wind_speed_min": "Min Wind Speed (km/h)",
            "best_wind_speed_max": "Max Wind Speed (km/h)",
        }
