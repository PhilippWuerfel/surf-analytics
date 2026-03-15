"""Session condition analysis and preference derivation."""

import math

from weather.models import WeatherData

from ..models import UserSurfSpotPreferences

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


def get_session_condition_chart_data(spot, user, prefs=None):
    """Build chart data for session condition distributions on spot detail.

    Args:
        spot: SurfSpot instance
        user: User instance
        prefs: UserSurfSpotPreferences instance (optional, looked up if not provided)

    Returns dict with binned data for histograms, polar charts, and scatter plot.
    Returns None if no sessions have weather data.

    """
    session_means = _collect_session_weather(spot, user)
    if not session_means:
        return None

    if prefs is None:
        prefs = UserSurfSpotPreferences.objects.filter(user=user, spot=spot).first()

    fav_count = sum(1 for s in session_means if s["favorite"])

    def _extract(field, fav_only=False):
        return [
            s[field]
            for s in session_means
            if s[field] is not None and (not fav_only or s["favorite"])
        ]

    def _pref_val(field_name):
        if prefs is None:
            return None
        return getattr(prefs, field_name, None)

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
            "best_min": _pref_val(best_min_field) if best_min_field else None,
            "best_max": _pref_val(best_max_field) if best_max_field else None,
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
            "best_min": _pref_val(best_min_field) if best_min_field else None,
            "best_max": _pref_val(best_max_field) if best_max_field else None,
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
    if prefs and all(
        getattr(prefs, f, None) is not None
        for f in [
            "best_swell_size_min",
            "best_swell_size_max",
            "best_swell_wave_period_min",
            "best_swell_wave_period_max",
        ]
    ):
        best_rect = {
            "x_min": prefs.best_swell_wave_period_min,
            "x_max": prefs.best_swell_wave_period_max,
            "y_min": prefs.best_swell_size_min,
            "y_max": prefs.best_swell_size_max,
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


# --- Derive preferences from session history ---

MIN_SESSIONS_FOR_SUGGEST = 5
_PERCENTILE_LOW = 10
_PERCENTILE_HIGH = 90
_DIRECTION_TOLERANCE_DEG = 15
_SCALAR_TOLERANCE_FRAC = 0.15


def _circular_percentile(angles_deg, low_pct, high_pct):
    """Percentile range for circular data (degrees 0-360).

    Finds the smallest arc that contains (high_pct - low_pct)% of the data.
    Returns (start_deg, end_deg) or None if insufficient data.
    """
    if len(angles_deg) < 2:
        return None

    sorted_angles = sorted(a % 360 for a in angles_deg)
    n = len(sorted_angles)
    coverage = (high_pct - low_pct) / 100.0
    window_size = max(1, int(math.ceil(n * coverage)))

    if window_size >= n:
        return (sorted_angles[0], sorted_angles[-1])

    best_arc = 361
    best_start = 0
    best_end = 0

    for i in range(n):
        j = (i + window_size - 1) % n
        start = sorted_angles[i]
        end = sorted_angles[j]
        arc = (end - start) % 360
        if arc < best_arc:
            best_arc = arc
            best_start = start
            best_end = end

    return (best_start, best_end)


def _percentile(values, pct):
    """Compute percentile without numpy."""
    sorted_v = sorted(values)
    n = len(sorted_v)
    k = (pct / 100.0) * (n - 1)
    f = math.floor(k)
    c = math.ceil(k)
    if f == c:
        return sorted_v[int(k)]
    return sorted_v[f] * (c - k) + sorted_v[c] * (k - f)


def derive_spot_preferences(spot, user):
    """Derive preference suggestions from session weather data using P10-P90 ranges.

    Returns dict of suggested field values, or None if < MIN_SESSIONS sessions.
    """
    session_weather = _collect_session_weather(spot, user)
    if len(session_weather) < MIN_SESSIONS_FOR_SUGGEST:
        return None

    prefs = {}

    # Swell direction (circular)
    swell_dirs = [
        r["swell_wave_direction"]
        for r in session_weather
        if r.get("swell_wave_direction") is not None
    ]
    if len(swell_dirs) >= 2:
        result = _circular_percentile(swell_dirs, _PERCENTILE_LOW, _PERCENTILE_HIGH)
        if result:
            lo, hi = result
            prefs["best_swell_direction_min"] = round(
                (lo - _DIRECTION_TOLERANCE_DEG) % 360
            )
            prefs["best_swell_direction_max"] = round(
                (hi + _DIRECTION_TOLERANCE_DEG) % 360
            )

    # Wind direction (circular)
    wind_dirs = [
        r["wind_direction"]
        for r in session_weather
        if r.get("wind_direction") is not None
    ]
    if len(wind_dirs) >= 2:
        result = _circular_percentile(wind_dirs, _PERCENTILE_LOW, _PERCENTILE_HIGH)
        if result:
            lo, hi = result
            prefs["best_wind_direction_min"] = round(
                (lo - _DIRECTION_TOLERANCE_DEG) % 360
            )
            prefs["best_wind_direction_max"] = round(
                (hi + _DIRECTION_TOLERANCE_DEG) % 360
            )

    # Swell size (scalar)
    swell_sizes = [
        r["swell_wave_height"]
        for r in session_weather
        if r.get("swell_wave_height") is not None
    ]
    if len(swell_sizes) >= 2:
        lo = _percentile(swell_sizes, _PERCENTILE_LOW)
        hi = _percentile(swell_sizes, _PERCENTILE_HIGH)
        rng = max(hi - lo, 0.1)
        prefs["best_swell_size_min"] = round(
            max(0, lo - rng * _SCALAR_TOLERANCE_FRAC), 2
        )
        prefs["best_swell_size_max"] = round(hi + rng * _SCALAR_TOLERANCE_FRAC, 2)

    # Swell period (scalar)
    swell_periods = [
        r["swell_wave_period"]
        for r in session_weather
        if r.get("swell_wave_period") is not None
    ]
    if len(swell_periods) >= 2:
        lo = _percentile(swell_periods, _PERCENTILE_LOW)
        hi = _percentile(swell_periods, _PERCENTILE_HIGH)
        rng = max(hi - lo, 1.0)
        prefs["best_swell_wave_period_min"] = round(
            max(0, lo - rng * _SCALAR_TOLERANCE_FRAC), 1
        )
        prefs["best_swell_wave_period_max"] = round(
            hi + rng * _SCALAR_TOLERANCE_FRAC, 1
        )

    # Wind speed (scalar)
    wind_speeds = [
        r["wind_speed"] for r in session_weather if r.get("wind_speed") is not None
    ]
    if len(wind_speeds) >= 2:
        lo = _percentile(wind_speeds, _PERCENTILE_LOW)
        hi = _percentile(wind_speeds, _PERCENTILE_HIGH)
        rng = max(hi - lo, 0.5)
        prefs["best_wind_speed_min"] = round(
            max(0, lo - rng * _SCALAR_TOLERANCE_FRAC), 1
        )
        prefs["best_wind_speed_max"] = round(hi + rng * _SCALAR_TOLERANCE_FRAC, 1)

    return prefs if prefs else None


def get_insights_tab_context(spot, user):
    """Assemble context for the spot Insights tab partial."""
    from ..utils import get_spot_timezone

    spot_tz = get_spot_timezone(spot)
    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(user=user, spot=spot)
    session_stats = spot.session_stats_set.filter(user=user).first()
    chart_data = get_session_condition_chart_data(spot, user, prefs=prefs)
    session_count = spot.sessions.filter(user=user).count()

    sessions_until_suggest = max(0, MIN_SESSIONS_FOR_SUGGEST - session_count)

    return {
        "spot": spot,
        "spot_tz": spot_tz,
        "prefs": prefs,
        "session_stats": session_stats,
        "session_count": session_count,
        "min_sessions_for_suggest": MIN_SESSIONS_FOR_SUGGEST,
        "sessions_until_suggest": sessions_until_suggest,
        "chart_data": chart_data,
    }
