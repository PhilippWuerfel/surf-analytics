"""Session/check weather context assembly."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any

from weather.models import WeatherData

from ..utils import get_spot_timezone
from .forecast import get_forecast_day_context

if TYPE_CHECKING:
    from ..models import SurfSession, SurfSpot, SurfSpotCheck


def get_hourly_weather(
    spot: SurfSpot, dt: datetime, duration_hours: int = 0
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    """Fetch hourly weather data around a datetime for a spot.

    Returns (session_weather, hourly_weather) where session_weather is the
    closest data point to dt, and hourly_weather is the full timeline.
    """
    # 1h before + duration + 1h after, capped at 5h total
    total_hours = 1 + duration_hours + 1
    if total_hours > 5:
        duration_hours = 3

    start_time = dt - timedelta(hours=1)
    end_time = dt + timedelta(hours=duration_hours + 1)

    weather_qs = WeatherData.objects.filter(
        surfspot=spot, datetime__range=(start_time, end_time)
    ).order_by("datetime")

    hourly_weather = []
    for wd in weather_qs:
        hourly_weather.append(
            {
                "datetime": wd.datetime,
                "primary_swell": {
                    "height": wd.swell_wave_height or 0,
                    "direction": wd.swell_wave_direction or 0,
                    "period": wd.swell_wave_period or 0,
                },
                "secondary_swell": {
                    "height": wd.secondary_swell_wave_height or 0,
                    "direction": wd.secondary_swell_wave_direction or 0,
                    "period": wd.secondary_swell_wave_period or 0,
                },
                "wind": {
                    "speed": wd.wind_speed or 0,
                    "direction": wd.wind_direction or 0,
                },
                "sea_level": wd.sea_level_height_msl or 0,
                "temperature": wd.air_temperature,
                "is_session_time": (
                    dt <= wd.datetime <= dt + timedelta(hours=duration_hours)
                ),
            }
        )

    closest = None
    if hourly_weather:
        closest = min(
            hourly_weather,
            key=lambda x: abs((x["datetime"] - dt).total_seconds()),
        )

    return closest, hourly_weather


def _log_entry_detail_context(
    entry: SurfSession | SurfSpotCheck,
    context_key: str,
    highlight_label: str,
    duration_hours: float | None = None,
) -> dict[str, Any]:
    """Shared logic for session/check detail context assembly."""
    spot = entry.surfspot
    spot_tz = get_spot_timezone(spot)
    local_dt = entry.datetime.astimezone(spot_tz)
    start_hour = local_dt.hour + local_dt.minute / 60

    highlight = {
        "startHour": round(start_hour, 2),
        "endHour": round(min(24, start_hour + duration_hours), 2)
        if duration_hours
        else None,
        "color": "#ef4444",
        "label": highlight_label,
    }

    ctx = get_forecast_day_context(
        spot, local_dt.date().isoformat(), entry.user, highlights=[highlight]
    )

    return {context_key: entry, **ctx}


def get_session_detail_context(session: SurfSession) -> dict[str, Any]:
    """Assemble weather context for session detail page."""
    duration_hours = 2
    if hasattr(session, "elapsed_time") and session.elapsed_time:
        duration_hours = session.elapsed_time.total_seconds() / 3600

    return _log_entry_detail_context(
        session, "session", "Session", duration_hours=duration_hours
    )


def get_spot_check_detail_context(spot_check: SurfSpotCheck) -> dict[str, Any]:
    """Assemble weather context for spot check detail page."""
    return _log_entry_detail_context(spot_check, "spot_check", "Observation")
