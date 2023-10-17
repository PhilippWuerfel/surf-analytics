from django import forms

from .models import SurfRide, SurfSession, SurfSpot


class SurfSpotForm(forms.ModelForm):
    """Form to manage SurfSpot model."""

    class Meta:
        model = SurfSpot
        fields = "__all__"
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Name"}),
            "latitude": forms.TextInput(attrs={"placeholder": "Latitude"}),
            "longitude": forms.TextInput(attrs={"placeholder": "Longitude"}),
            "country_code": forms.Select(attrs={"placeholder": "Name"}),
        }


class SurfSessionForm(forms.ModelForm):
    class Meta:
        model = SurfSession
        fields = "__all__"


class SurfSessionCsvForm(forms.ModelForm):
    """Upload SurfSession via csv file."""

    csv_file = forms.FileField(
        label="Upload CSV File",
        help_text="Upload a CSV file containing SurfSession data.",
    )

    class Meta:
        model = SurfSession
        fields = "__all__"


class SurfRideForm(forms.ModelForm):
    class Meta:
        model = SurfRide
        fields = "__all__"
