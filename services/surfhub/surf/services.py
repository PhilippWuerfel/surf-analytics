"""Surf spot recommendation and analysis services."""

import math

from django.contrib.auth import get_user_model

from weather.models import WeatherData
from weather.services import (
    weather_service_manager,
)

from .models import SurfSpot

User = get_user_model()

# Weather fields to collect for chart distributions
_CHART_FIELDS = [
    "swell_wave_height",
    "swell_wave_direction",
    "swell_wave_period",
    "wind_speed",
    "wind_direction",
    "gust",
]

_MAX_MATCH_HOURS = 2
_NUM_SECTORS = 36
_SECTOR_WIDTH = 360.0 / _NUM_SECTORS  # 10 degrees


def _mean_angle(angles):
    """Compute mean of circular angles (degrees)."""
    sin_sum = sum(math.sin(math.radians(a)) for a in angles)
    cos_sum = sum(math.cos(math.radians(a)) for a in angles)
    return math.degrees(math.atan2(sin_sum, cos_sum)) % 360


def _bin_circular(values, num_sectors=_NUM_SECTORS):
    """Bin direction values (0-360) into compass sectors.

    Returns list of counts, one per sector. Sector 0 = N (centered on 0 deg).
    """
    counts = [0] * num_sectors
    sector_width = 360.0 / num_sectors
    half = sector_width / 2.0
    for v in values:
        # Shift so sector 0 is centered on 0 degrees
        idx = int(((v + half) % 360) / sector_width)
        counts[idx % num_sectors] += 1
    return counts


def _bin_linear(values, num_bins=10, bin_min=None, bin_max=None):
    """Bin scalar values into equal-width histogram bins.

    If bin_min/bin_max provided, use those as range (for aligning fav bins with all bins).
    Returns (bin_centers, counts, v_min, v_max) where bin_centers are numeric midpoints.
    """
    if not values:
        return [], [], None, None
    v_min = bin_min if bin_min is not None else min(values)
    v_max = bin_max if bin_max is not None else max(values)
    if v_min == v_max:
        return [round(v_min, 2)], [len(values)], v_min, v_max
    bin_width = (v_max - v_min) / num_bins
    counts = [0] * num_bins
    centers = []
    for i in range(num_bins):
        lo = v_min + i * bin_width
        hi = v_min + (i + 1) * bin_width
        centers.append(round((lo + hi) / 2, 2))
    for v in values:
        idx = int((v - v_min) / bin_width)
        if idx >= num_bins:
            idx = num_bins - 1
        if idx < 0:
            idx = 0
        counts[idx] += 1
    return centers, counts, v_min, v_max


def _collect_session_weather(spot, user):
    """Collect nearest weather record per session for chart distributions.

    Matches each session to the single closest weather record within _MAX_MATCH_HOURS.
    Returns list of dicts, each with weather field values and 'favorite' bool.
    """
    sessions = spot.sessions.filter(user=user).order_by("datetime")
    if not sessions.exists():
        return []

    from datetime import timedelta

    max_delta = timedelta(hours=_MAX_MATCH_HOURS)

    results = []
    for session in sessions:
        # Query only weather records within matching window, find nearest
        candidates = WeatherData.objects.filter(
            surfspot=spot,
            datetime__gte=session.datetime - max_delta,
            datetime__lte=session.datetime + max_delta,
        )
        nearest = min(
            candidates,
            key=lambda w: abs((w.datetime - session.datetime).total_seconds()),
            default=None,
        )

        if nearest is None:
            continue

        record = {}
        has_data = False
        for field in _CHART_FIELDS:
            val = getattr(nearest, field, None)
            record[field] = val
            if val is not None:
                has_data = True

        if has_data:
            record["favorite"] = bool(session.favorite)
            results.append(record)

    return results


def get_session_condition_chart_data(spot, user):
    """Build chart data for session condition distributions on spot detail.

    Returns dict with binned data for histograms, polar charts, and scatter plot.
    Returns None if no sessions have weather data.
    """
    session_means = _collect_session_weather(spot, user)
    if not session_means:
        return None

    fav_count = sum(1 for s in session_means if s["favorite"])

    def _extract(field, fav_only=False):
        return [
            s[field]
            for s in session_means
            if s[field] is not None and (not fav_only or s["favorite"])
        ]

    def _build_histogram(field, best_min_field, best_max_field, unit):
        all_vals = _extract(field)
        fav_vals = _extract(field, fav_only=True)
        if not all_vals:
            return None
        centers, all_counts, v_min, v_max = _bin_linear(all_vals)
        num_bins = len(centers)
        if fav_vals and num_bins > 0:
            _, fav_counts, _, _ = _bin_linear(
                fav_vals, num_bins=num_bins, bin_min=v_min, bin_max=v_max
            )
        else:
            fav_counts = [0] * num_bins
        return {
            "bin_centers": centers,
            "all_counts": all_counts,
            "fav_counts": fav_counts,
            "best_min": getattr(spot, best_min_field, None) if best_min_field else None,
            "best_max": getattr(spot, best_max_field, None) if best_max_field else None,
            "unit": unit,
        }

    def _build_polar(field, best_min_field, best_max_field):
        all_vals = _extract(field)
        fav_vals = _extract(field, fav_only=True)
        if not all_vals:
            return None
        angles = [i * _SECTOR_WIDTH for i in range(_NUM_SECTORS)]
        return {
            "angles": angles,
            "all_counts": _bin_circular(all_vals),
            "fav_counts": _bin_circular(fav_vals) if fav_vals else [0] * _NUM_SECTORS,
            "best_min": getattr(spot, best_min_field, None) if best_min_field else None,
            "best_max": getattr(spot, best_max_field, None) if best_max_field else None,
        }

    # Scatter plot: swell height (y) vs period (x)
    scatter_all_x, scatter_all_y = [], []
    for s in session_means:
        if s["swell_wave_height"] is not None and s["swell_wave_period"] is not None:
            if not s["favorite"]:
                scatter_all_x.append(round(s["swell_wave_period"], 2))
                scatter_all_y.append(round(s["swell_wave_height"], 2))

    scatter_fav_x, scatter_fav_y = [], []
    for s in session_means:
        if s["swell_wave_height"] is not None and s["swell_wave_period"] is not None:
            if s["favorite"]:
                scatter_fav_x.append(round(s["swell_wave_period"], 2))
                scatter_fav_y.append(round(s["swell_wave_height"], 2))

    best_rect = None
    if (
        spot.best_swell_size_min is not None
        and spot.best_swell_size_max is not None
        and spot.best_swell_wave_period_min is not None
        and spot.best_swell_wave_period_max is not None
    ):
        best_rect = {
            "x_min": spot.best_swell_wave_period_min,
            "x_max": spot.best_swell_wave_period_max,
            "y_min": spot.best_swell_size_min,
            "y_max": spot.best_swell_size_max,
        }

    swell_scatter = {
        "all_x": scatter_all_x,
        "all_y": scatter_all_y,
        "fav_x": scatter_fav_x,
        "fav_y": scatter_fav_y,
        "best_rect": best_rect,
        "x_label": "Period (s)",
        "y_label": "Height (m)",
    }

    return {
        "swell_height": _build_histogram(
            "swell_wave_height", "best_swell_size_min", "best_swell_size_max", "m"
        ),
        "swell_direction": _build_polar(
            "swell_wave_direction",
            "best_swell_direction_min",
            "best_swell_direction_max",
        ),
        "swell_scatter": swell_scatter if (scatter_all_x or scatter_fav_x) else None,
        "wind_speed": _build_histogram(
            "wind_speed", "best_wind_speed_min", "best_wind_speed_max", "km/h"
        ),
        "wind_gust": _build_histogram("gust", None, None, "km/h"),
        "wind_direction": _build_polar(
            "wind_direction", "best_wind_direction_min", "best_wind_direction_max"
        ),
        "session_count": len(session_means),
        "fav_count": fav_count,
    }


class SpotRecommendationService:
    """Service for recommending surf spots based on conditions and user preferences."""

    def __init__(self):
        self.weather_service = weather_service_manager

    def get_recommended_spots_for_user(self, user: User, limit: int = 10) -> list[dict]:
        """Get recommended spots for a user. TODO: implement actual scoring."""
        return SurfSpot.objects.filter(created_by=user)[:limit]


# Initialize service instance
recommendation_service = SpotRecommendationService()
