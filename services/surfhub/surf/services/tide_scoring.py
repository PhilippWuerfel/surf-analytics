"""Tide phase computation utilities for scoring.

Shared by forecast.py (per-hour phase injection) and analytics.py
(historical session phase lookup). All functions are pure or DB-read-only.
"""

from __future__ import annotations

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def interpolate_tide_height(hour: float, tide_points: list[dict]) -> float | None:
    """Linearly interpolate tide height at a fractional hour from 10-min grid.

    Args:
        hour: fractional hour (e.g. 9.5 = 09:30)
        tide_points: [{hour: float, height: float}, ...] sorted by hour

    Returns:
        Height in meters or None if no data.

    """
    if not tide_points:
        return None

    # Exact or beyond bounds
    if hour <= tide_points[0]["hour"]:
        return tide_points[0]["height"]
    if hour >= tide_points[-1]["hour"]:
        return tide_points[-1]["height"]

    # Find bracketing points
    for i in range(len(tide_points) - 1):
        p0 = tide_points[i]
        p1 = tide_points[i + 1]
        if p0["hour"] <= hour <= p1["hour"]:
            span = p1["hour"] - p0["hour"]
            if span <= 0:
                return p0["height"]
            t = (hour - p0["hour"]) / span
            return p0["height"] + t * (p1["height"] - p0["height"])

    return None


def compute_tide_phase(
    height: float | None,
    tide_extremes: list[dict],
    hour: float,
) -> float | None:
    """Compute tide phase (0.0=low, 1.0=high) for a given height and hour.

    Finds the surrounding low and high tide extremes, normalizes height
    to a 0-1 phase between them.

    Args:
        height: interpolated tide height at this hour (meters MSL)
        tide_extremes: [{type: "high"|"low", hour: float, height: float}, ...]
        hour: fractional hour for context (finding surrounding extremes)

    Returns:
        Phase 0.0-1.0, or None if insufficient data.

    """
    if height is None or not tide_extremes:
        return None

    # Find nearest low and high extremes (before and after this hour)
    prev_low = prev_high = None
    next_low = next_high = None

    for ex in tide_extremes:
        if ex["hour"] <= hour:
            if ex["type"] == "low":
                prev_low = ex
            else:
                prev_high = ex
        else:
            if ex["type"] == "low" and next_low is None:
                next_low = ex
            elif ex["type"] == "high" and next_high is None:
                next_high = ex

    # Pick the best low and high to bracket this hour
    low = prev_low or next_low
    high = prev_high or next_high

    if low is None or high is None:
        # Fall back: use min/max of all extremes
        lows = [e for e in tide_extremes if e["type"] == "low"]
        highs = [e for e in tide_extremes if e["type"] == "high"]
        if not lows or not highs:
            return None
        low = min(lows, key=lambda e: e["height"])
        high = max(highs, key=lambda e: e["height"])

    low_h = low["height"]
    high_h = high["height"]
    rng = high_h - low_h

    if rng <= 0:
        return 0.5  # no tidal range (e.g. lake)

    phase = (height - low_h) / rng
    return max(0.0, min(1.0, phase))


def lookup_tide_at_datetime(
    spot_id: int, dt: datetime
) -> tuple[float | None, float | None]:
    """Look up tide height and phase for a spot at a specific datetime.

    Queries TidePrediction within ±8h window, computes height and phase.
    Used for historical session lookups (auto-derivation).

    Returns (tide_height, tide_phase) or (None, None) if no data.
    """
    from weather.models import TidePrediction

    utc_dt = dt.astimezone(ZoneInfo("UTC"))
    window_start = utc_dt - timedelta(hours=8)
    window_end = utc_dt + timedelta(hours=8)

    predictions = list(
        TidePrediction.objects.filter(
            surfspot_id=spot_id,
            datetime__gte=window_start,
            datetime__lt=window_end,
        )
        .order_by("datetime")
        .values_list("datetime", "height", "is_high", "is_low")
    )

    if not predictions:
        return None, None

    # Build tide_points and tide_extremes relative to utc_dt's hour
    # Use hours offset from window_start for consistent coordinate system
    tide_points = []
    tide_extremes = []
    for p_dt, p_height, p_is_high, p_is_low in predictions:
        offset_hours = (p_dt - window_start).total_seconds() / 3600
        tide_points.append({"hour": offset_hours, "height": p_height})
        if p_is_high or p_is_low:
            tide_extremes.append(
                {
                    "type": "high" if p_is_high else "low",
                    "hour": offset_hours,
                    "height": p_height,
                }
            )

    target_hour = (utc_dt - window_start).total_seconds() / 3600
    height = interpolate_tide_height(target_hour, tide_points)
    phase = compute_tide_phase(height, tide_extremes, target_hour)

    return height, phase
