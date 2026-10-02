"""Opt-in provider compatibility checks; application behavior is tested offline."""

from __future__ import annotations

from datetime import datetime

import pytest

from weather.services import OpenMeteoWeatherService

pytestmark = [pytest.mark.integration, pytest.mark.live_provider]


@pytest.mark.parametrize(
    ("method_name", "parameters_method", "expected_units"),
    [
        (
            "_get_marine_data",
            "get_marine_parameters",
            {"wave_height": "m", "wave_period": "s", "sea_surface_temperature": "°C"},
        ),
        (
            "_get_weather_data",
            "get_weather_parameters",
            {
                "wind_speed_10m": "km/h",
                "temperature_2m": "°C",
                "surface_pressure": "hPa",
            },
        ),
    ],
    ids=["marine", "weather"],
)
def test_open_meteo_response_compatibility(
    method_name: str, parameters_method: str, expected_units: dict[str, str]
) -> None:
    """Make one request per endpoint and check the shape, units and UTC contract."""
    service = OpenMeteoWeatherService()
    try:
        result = getattr(service, method_name)(37.041425, -8.894398, hours=24)
    finally:
        service.session.close()

    assert result is not None, (
        "Provider request failed; live compatibility is unverified"
    )
    assert result["utc_offset_seconds"] == 0
    hourly = result["hourly"]
    times = hourly["time"]
    assert isinstance(times, list)
    assert times
    for value in times:
        datetime.fromisoformat(value)

    for field in getattr(service, parameters_method)():
        values = hourly[field]
        assert isinstance(values, list)
        assert len(values) == len(times)
        assert all(value is None or isinstance(value, int | float) for value in values)

    for field, unit in expected_units.items():
        assert result["hourly_units"][field] == unit
