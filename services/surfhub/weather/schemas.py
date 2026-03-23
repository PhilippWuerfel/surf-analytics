"""Pydantic models for weather service layer data structures."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class TidePoint(BaseModel):
    """Single tide height measurement at a fractional hour."""

    hour: float
    height: float


class TideExtreme(BaseModel):
    """High or low tide extreme with display label."""

    type: Literal["high", "low"]
    hour: float
    height: float
    time_label: str = ""


class TidalInfo(BaseModel):
    """Tidal range and strength classification for a day."""

    tidal_range: float
    tidal_strength: Literal["weak", "moderate", "strong"] | None = None


class WeatherRow(BaseModel, frozen=True):
    """Normalized weather snapshot used across scoring, analytics, and forecast.

    Subset of WeatherData fields that the service layer actually operates on.
    All values stored in metric units.
    """

    swell_wave_height: float | None = None
    swell_wave_direction: float | None = None
    swell_wave_period: float | None = None
    secondary_swell_wave_height: float | None = None
    secondary_swell_wave_direction: float | None = None
    secondary_swell_wave_period: float | None = None
    wind_speed: float | None = None
    wind_direction: float | None = None
    gust: float | None = None
    air_temperature: float | None = None
    sea_surface_temperature: float | None = None
    sea_level_height_msl: float | None = None
    tide_height: float | None = None
    tide_phase: float | None = None
