import json

from django import forms
from django_countries import countries


class SearchableCountryWidget(forms.Widget):
    """A searchable dropdown widget for django-countries CountryField.

    Uses vanilla JavaScript for client-side search functionality with a 5-result limit.

    Features:
    - Real-time search filtering as user types
    - Click to select from dropdown
    - Mobile-friendly with limited results (max 5 shown)
    - Matches both country names and country codes
    """

    template_name = "components/searchable_country_select.html"

    def __init__(self, attrs=None):
        default_attrs = {
            "class": "block w-full rounded-md border-gray-300 shadow-sm focus:border-blue-500 focus:ring-blue-500"
        }
        if attrs:
            default_attrs.update(attrs)
        super().__init__(default_attrs)

    def format_value(self, value):
        """Convert the field value to display format."""
        if value:
            return str(value)
        return ""

    def get_context(self, name, value, attrs):
        """Build the context for template rendering."""
        context = super().get_context(name, value, attrs)

        # Get all countries as list of (code, name) tuples
        country_choices = []
        for code, name in countries:
            country_choices.append(
                {
                    "code": code,
                    "name": str(name),
                    "selected": code == value if value else False,
                }
            )

        # Find selected country name for display
        selected_name = ""
        if value:
            for country in country_choices:
                if country["code"] == value:
                    selected_name = country["name"]
                    break

        context["widget"].update(
            {
                "countries": country_choices,
                "selected_name": selected_name,
                "countries_json": json.dumps(country_choices),
            }
        )

        return context

    def value_from_datadict(self, data, files, name):
        """Extract the value from form data."""
        return data.get(name)

    class Media:
        """No additional CSS/JS dependencies - uses vanilla JavaScript."""

        pass
