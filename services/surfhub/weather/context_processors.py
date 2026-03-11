"""Context processors for unit-related template variables."""

from django.db import models

from surf.models import SurfSpotSessionStats, UserSurfSpotPreferences
from surfhub.units import get_units_for_fields

from .models import WeatherData

# Pre-compute session stats field names once (only FloatFields have units)
_SESSION_STATS_FIELDS = [
    f.name
    for f in SurfSpotSessionStats._meta.fields
    if isinstance(f, models.FloatField)
]


def units(request):
    """Add unit information to all template contexts."""
    if hasattr(request, "user") and request.user.is_authenticated:
        preferred_units = getattr(request.user, "preferred_units", "metric")
    else:
        preferred_units = "metric"

    return {
        "weather_data_units": WeatherData.get_units(preferred_units),
        "spot_pref_units": UserSurfSpotPreferences.get_units(preferred_units),
        "session_stats_units": get_units_for_fields(
            _SESSION_STATS_FIELDS, preferred_units
        ),
        "user_units": preferred_units,
    }
