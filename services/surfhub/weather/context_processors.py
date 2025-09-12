"""Context processors for unit-related template variables."""

from surf.models import SurfSpot

from .models import WeatherData


def units(request):
    """Add unit information to all template contexts.

    Makes unit symbols available globally in templates based on user preferences.
    Usage in templates:
    - {{ weather_data_units.wind_speed }}, {{ weather_data_units.wave_height }}
    - {{ surf_spot_units.best_swell_size_min }}, {{ surf_spot_units.best_wind_speed_max }}

    Args:
        request: Django HTTP request object

    Returns:
        dict: Context variables with unit information

    """
    if hasattr(request, "user") and request.user.is_authenticated:
        # Use user's preferred units
        preferred_units = getattr(request.user, "preferred_units", "metric")
        return {
            "weather_data_units": WeatherData.get_units(preferred_units),
            "surf_spot_units": SurfSpot.get_units(preferred_units),
            "user_units": preferred_units,
        }

    # Default to metric for anonymous users
    return {
        "weather_data_units": WeatherData.get_units("metric"),
        "surf_spot_units": SurfSpot.get_units("metric"),
        "user_units": "metric",
    }
