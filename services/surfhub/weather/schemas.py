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
