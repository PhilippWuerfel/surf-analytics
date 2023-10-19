from django import forms
from django.forms import formset_factory, modelformset_factory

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
        fields = (
            "surfspot",
            # "user",
            "datetime",
            "crowd_rating",
            "surf_condition_rating",
            "comment",
            "favorite",
            "title",
            "distance",
            "calories",
            "session_time",
            "avg_hr",
            "max_hr",
            "aerobic_te",
            "avg_speed",
            "max_speed",
            "total_waves",
            "longest_wave",
            "surf_time",
            "surf_distance",
            "avg_surf_speed",
            "moving_time",
            "elapsed_time",
        )
        widgets = {
            "surfspot": forms.Select(attrs={"title": "Surfspot"}),
            # "user": forms.HiddenInput(),
            "datetime": forms.DateTimeInput(attrs={"title": ""}),
            "crowd_rating": forms.Select(attrs={"title": "Crowd Rating"}),
            "surf_condition_rating": forms.Select(
                attrs={"title": "Surf Condition Rating"}
            ),
            "comment": forms.TextInput(
                attrs={"title": "Comment", "placeholder": "Comment"}
            ),
            "favorite": forms.CheckboxInput(
                attrs={"title": "Favorite", "placeholder": "Favorite"}
            ),
            "distance": forms.HiddenInput(),
            "calories": forms.HiddenInput(),
            "session_time": forms.HiddenInput(),
            "avg_hr": forms.HiddenInput(),
            "max_hr": forms.HiddenInput(),
            "aerobic_te": forms.HiddenInput(),
            "avg_speed": forms.HiddenInput(),
            "max_speed": forms.HiddenInput(),
            "total_waves": forms.HiddenInput(
                attrs={"title": "Total Waves", "placeholder": "Total Waves"}
            ),
            "longest_wave": forms.HiddenInput(
                attrs={"title": "Longest Wave", "placeholder": "Longest Wave"}
            ),
            "surf_time": forms.HiddenInput(
                attrs={"title": "Surf Time", "placeholder": "Surf Time"}
            ),
            "surf_distance": forms.HiddenInput(
                attrs={"title": "Surf Distance", "placeholder": "Surf Distance"}
            ),
            "avg_surf_speed": forms.HiddenInput(
                attrs={"title": "Avg Surf Speed", "placeholder": "Avg Surf Speed"}
            ),
            "moving_time": forms.HiddenInput(
                attrs={"title": "Moving Time", "placeholder": "Moving Time"}
            ),
            "elapsed_time": forms.HiddenInput(
                attrs={"title": "Elapsed Time", "placeholder": "Elapsed Time"}
            ),
        }


class CsvForm(forms.Form):
    """Upload SurfSession via csv file."""

    csv_file = forms.FileField(
        label="Upload CSV File",
        help_text="Upload a CSV file containing SurfSession data.",
    )

    class Meta:
        fields = "__all__"
        widgets = {
            "csv_file": forms.FileInput(attrs={"placeholder": "CSV File"}),
        }


class SurfRideForm(forms.ModelForm):
    class Meta:
        model = SurfRide
        fields = "__all__"
