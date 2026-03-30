"""Pydantic models for surf service layer data structures."""

from __future__ import annotations

from pydantic import BaseModel

from weather.schemas import TideExtreme, TidePoint


class ScoreBreakdown(BaseModel):
    """Per-dimension preference score breakdown for display."""

    total: float | None
    total_pct: int | None
    dimensions: dict[str, float]
    configured_count: int


class ForecastHour(BaseModel):
    """Single hour of forecast data for the conditions viz component."""

    hour: int
    time_label: str
    swell_height: float | None = None
    swell_direction: float | None = None
    swell_period: float | None = None
    secondary_swell_height: float | None = None
    secondary_swell_direction: float | None = None
    secondary_swell_period: float | None = None
    wind_speed: float | None = None
    wind_direction: float | None = None
    gust: float | None = None
    air_temperature: float | None = None
    water_temperature: float | None = None
    sea_level: float | None = None
    tide_height: float | None = None
    tide_phase: float | None = None
    pref_score: float | None = None


class PreferenceRange(BaseModel):
    """User preference ranges serialized for the frontend JS component."""

    swell_dir_min: float | None = None
    swell_dir_max: float | None = None
    swell_size_min: float | None = None
    swell_size_max: float | None = None
    swell_period_min: float | None = None
    swell_period_max: float | None = None
    wind_dir_min: float | None = None
    wind_dir_max: float | None = None
    wind_speed_min: float | None = None
    wind_speed_max: float | None = None
    tide: str | None = None


class ForecastDay(BaseModel):
    """Complete forecast day payload for the conditionsViz JS component."""

    hours: list[ForecastHour]
    tide: list[TidePoint]
    tide_extremes: list[TideExtreme]
    tidal_range: float | None = None
    tidal_strength: str | None = None
    is_today: bool
    day_label: str
    tz_label: str
    now_hour: float
    now_time_label: str
    prefs: PreferenceRange
    sunrise_hour: float
    sunset_hour: float
    sunrise_label: str
    sunset_label: str
    units: dict[str, str] = {}
