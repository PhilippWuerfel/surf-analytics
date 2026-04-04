"""Centralized unit conversion and labeling utility.

All data is stored in metric units. This module provides a single source of truth
for converting to imperial and getting unit labels, based on field name substrings.
"""

from __future__ import annotations

# Metric → Imperial conversion functions
CONVERSIONS = {
    "length": lambda v: v * 3.28084,  # m → ft
    "speed": lambda v: v * 0.621371,  # km/h → mph
    "session_speed": lambda v: v * 0.621371,  # km/h → mph
    "distance": lambda v: v * 0.621371,  # km → mi
    "temperature": lambda v: (v * 9 / 5) + 32,  # °C → °F
    "precipitation": lambda v: v * 0.0393701,  # mm → in
    "pressure": lambda v: v * 0.029529983071445,  # hPa → inHg
    "snow_depth": lambda v: v * 0.393701,  # cm → in
}

UNIT_LABELS = {
    "metric": {
        "length": "m",
        "speed": "km/h",
        "session_speed": "km/h",
        "direction": "°",
        "period": "s",
        "temperature": "°C",
        "precipitation": "mm",
        "pressure": "hPa",
        "distance": "km",
        "snow_depth": "cm",
        "percentage": "%",
    },
    "imperial": {
        "length": "ft",
        "speed": "mph",
        "session_speed": "mph",
        "direction": "°",
        "period": "s",
        "temperature": "°F",
        "precipitation": "in",
        "pressure": "inHg",
        "distance": "mi",
        "snow_depth": "in",
        "percentage": "%",
    },
}

# Field name substring → unit type mapping (order matters for specificity)
_FIELD_TYPE_RULES = [
    ("temperature", "temperature"),
    ("snow_depth", "snow_depth"),
    ("precipitation", "precipitation"),
    ("pressure", "pressure"),
    ("visibility", "distance"),
    ("sea_level", "length"),
    ("swell_size", "length"),
    ("wave_height", "length"),
    ("longest_wave", "length"),
    ("surf_distance", "distance"),
    ("distance", "distance"),
    ("avg_surf_speed", "session_speed"),
    ("avg_speed", "session_speed"),
    ("max_speed", "session_speed"),
    ("wind_speed", "speed"),
    ("current_speed", "speed"),
    ("gust", "speed"),
    ("direction", "direction"),
    ("period", "period"),
    ("cover", "percentage"),
    ("humidity", "percentage"),
]

# --- Wind speed unit override support ---

WIND_SPEED_CONVERSIONS: dict[str, callable] = {
    "kmh": lambda v: v,  # identity (stored unit)
    "mph": lambda v: v * 0.621371,  # km/h → mph
    "ms": lambda v: v / 3.6,  # km/h → m/s
    "knots": lambda v: v / 1.852,  # km/h → knots
}

WIND_SPEED_LABELS: dict[str, str] = {
    "kmh": "km/h",
    "mph": "mph",
    "ms": "m/s",
    "knots": "knots",
}

WIND_SPEED_SYSTEM_DEFAULTS: dict[str, str] = {
    "metric": "kmh",
    "imperial": "mph",
}


def resolve_wind_speed_unit(
    preferred_units: str, preferred_wind_speed_unit: str = ""
) -> str:
    """Return resolved wind speed unit key (e.g. 'knots') given user prefs.

    If preferred_wind_speed_unit is set, use it directly.
    Otherwise fall back to the system default for the unit system.
    """
    if preferred_wind_speed_unit:
        return preferred_wind_speed_unit
    return WIND_SPEED_SYSTEM_DEFAULTS.get(preferred_units, "kmh")


def get_unit_type(field_name: str) -> str | None:
    """Map a field name to its physical unit type via substring matching.

    Returns None if the field doesn't have a recognized unit type.
    """
    for substring, unit_type in _FIELD_TYPE_RULES:
        if substring in field_name:
            return unit_type
    return None


def _is_speed_field(field_name: str) -> bool:
    """Check if a field name maps to the 'speed' unit type."""
    return get_unit_type(field_name) == "speed"


def convert_value(
    value: float | None,
    field_name: str,
    to_system: str = "imperial",
    wind_speed_unit: str = "",
) -> float | None:
    """Convert a single metric value to the target unit system.

    If wind_speed_unit is set and the field is a speed type, use the
    wind-speed-specific converter instead of the generic speed converter.
    """
    if value is None:
        return value
    unit_type = get_unit_type(field_name)
    if unit_type == "speed" and wind_speed_unit:
        converter = WIND_SPEED_CONVERSIONS.get(wind_speed_unit)
        if converter:
            return round(converter(value), 2)
        return value
    if to_system == "metric":
        return value
    converter = CONVERSIONS.get(unit_type)
    if converter:
        return round(converter(value), 2)
    return value


def get_unit_label(
    field_name: str, unit_system: str = "metric", wind_speed_unit: str = ""
) -> str:
    """Get the unit label string for a field name.

    If wind_speed_unit is set and the field is a speed type, return the
    wind-speed-specific label instead of the generic speed label.
    """
    unit_type = get_unit_type(field_name)
    if unit_type == "speed" and wind_speed_unit:
        return WIND_SPEED_LABELS.get(wind_speed_unit, "km/h")
    if unit_type:
        return UNIT_LABELS.get(unit_system, UNIT_LABELS["metric"]).get(unit_type, "")
    return ""


def get_units_for_fields(
    field_names: list[str],
    unit_system: str = "metric",
    wind_speed_unit: str = "",
) -> dict[str, str]:
    """Build a {field_name: unit_label} dict for a list of field names."""
    return {
        name: get_unit_label(name, unit_system, wind_speed_unit)
        for name in field_names
        if get_unit_type(name)
    }
