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


# ---------------------------------------------------------------------------
# Trip Planner schemas
# ---------------------------------------------------------------------------


class TripDayCell(BaseModel):
    """Single cell in the spot x day trip planner matrix."""

    date: str  # ISO date
    day_label: str  # "Mon 7"
    best_score: float | None = None
    avg_score: float | None = None
    best_hours: str | None = None  # "7:00–11:00" or "7:00, 14:00–16:00"
    best_hour: int | None = None


class TripSpotResult(BaseModel):
    """One row in the trip planner matrix."""

    spot_id: int
    spot_name: str
    region: str
    country: str
    distance_km: float
    days: list[TripDayCell]
    peak_score: float  # best score across all days, for ranking
    has_prefs: bool  # True = ranked section, False = discover section
