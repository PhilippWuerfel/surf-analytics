"""Context processors for unit-related template variables."""

from django.db import models

from surf.models import SurfSession, SurfSpotSessionStats, UserSurfSpotPreferences
from surfhub.units import get_units_for_fields, resolve_wind_speed_unit

from .models import WeatherData

# Pre-compute field names once (only FloatFields with recognized unit types)
_SESSION_STATS_FIELDS = [
    f.name
    for f in SurfSpotSessionStats._meta.fields
    if isinstance(f, models.FloatField)
]

_SESSION_FIELDS = [
    f.name for f in SurfSession._meta.fields if isinstance(f, models.FloatField)
]


def units(request):
    """Add unit information to all template contexts."""
    if hasattr(request, "user") and request.user.is_authenticated:
        preferred_units = getattr(request.user, "preferred_units", "metric")
        preferred_wind_speed_unit = getattr(
            request.user, "preferred_wind_speed_unit", ""
        )
    else:
        preferred_units = "metric"
        preferred_wind_speed_unit = ""

    wind_speed_unit = resolve_wind_speed_unit(
        preferred_units, preferred_wind_speed_unit
    )

    return {
        "weather_data_units": WeatherData.get_units(preferred_units, wind_speed_unit),
        "spot_pref_units": UserSurfSpotPreferences.get_units(
            preferred_units, wind_speed_unit
        ),
        "session_stats_units": get_units_for_fields(
            _SESSION_STATS_FIELDS, preferred_units, wind_speed_unit
        ),
        "session_units": get_units_for_fields(
            _SESSION_FIELDS, preferred_units, wind_speed_unit
        ),
        "user_units": preferred_units,
        "wind_speed_unit": wind_speed_unit,
    }
