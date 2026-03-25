"""Centralized unit conversion and labeling utility.

All data is stored in metric units. This module provides a single source of truth
for converting to imperial and getting unit labels, based on field name substrings.
"""

from __future__ import annotations

# Metric → Imperial conversion functions
CONVERSIONS = {
    "length": lambda v: v * 3.28084,  # m → ft
    "speed": lambda v: v * 0.621371,  # km/h → mph
    "temperature": lambda v: (v * 9 / 5) + 32,  # °C → °F
    "precipitation": lambda v: v * 0.0393701,  # mm → in
    "pressure": lambda v: v * 0.029529983071445,  # hPa → inHg
    "snow_depth": lambda v: v * 0.393701,  # cm → in
}

UNIT_LABELS = {
    "metric": {
        "length": "m",
        "speed": "km/h",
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
    ("wind_speed", "speed"),
    ("current_speed", "speed"),
    ("gust", "speed"),
    ("direction", "direction"),
    ("period", "period"),
    ("cover", "percentage"),
    ("humidity", "percentage"),
]


def get_unit_type(field_name: str) -> str | None:
    """Map a field name to its physical unit type via substring matching.

    Returns None if the field doesn't have a recognized unit type.
    """
    for substring, unit_type in _FIELD_TYPE_RULES:
        if substring in field_name:
            return unit_type
    return None


def convert_value(
    value: float | None, field_name: str, to_system: str = "imperial"
) -> float | None:
    """Convert a single metric value to the target unit system."""
    if value is None or to_system == "metric":
        return value
    unit_type = get_unit_type(field_name)
    converter = CONVERSIONS.get(unit_type)
    if converter:
        return round(converter(value), 2)
    return value


def get_unit_label(field_name: str, unit_system: str = "metric") -> str:
    """Get the unit label string for a field name."""
    unit_type = get_unit_type(field_name)
    if unit_type:
        return UNIT_LABELS.get(unit_system, UNIT_LABELS["metric"]).get(unit_type, "")
    return ""


def get_units_for_fields(
    field_names: list[str], unit_system: str = "metric"
) -> dict[str, str]:
    """Build a {field_name: unit_label} dict for a list of field names."""
    return {
        name: get_unit_label(name, unit_system)
        for name in field_names
        if get_unit_type(name)
    }
