"""Session condition analysis and preference derivation."""

import math

from weather.models import WeatherData

from ..models import SurfSpotCheck, UserSurfSpotPreferences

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

# Tracking metrics to include in chart data for bubble charts
_TRACKING_FIELDS = [
    "total_waves",
    "max_speed",
    "longest_wave",
    "surf_distance",
    "session_time",
]


def _mean_angle(angles):
    """Compute mean of circular angles (degrees)."""
    sin_sum = sum(math.sin(math.radians(a)) for a in angles)
    cos_sum = sum(math.cos(math.radians(a)) for a in angles)
    return math.degrees(math.atan2(sin_sum, cos_sum)) % 360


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


_RATING_GOOD = {4, 5}
_RATING_NEUTRAL = {3}
_RATING_POOR = {1, 2}


def _rating_bucket(rating):
    """Classify a surf_condition_rating into a bucket name."""
    if rating in _RATING_GOOD:
        return "good"
    if rating in _RATING_NEUTRAL:
        return "neutral"
    if rating in _RATING_POOR:
        return "poor"
    return "unrated"


_BUCKETS = ("favorite", "good", "neutral", "poor", "unrated")


def _bin_linear_by_rating(records, field, num_bins=10, bin_min=None, bin_max=None):
    """Bin records by field value and split counts into rating buckets.

    Favorites override rating — a favorite session goes into the "favorite"
    bucket regardless of its rating.

    Returns (centers, bucket_counts, v_min, v_max) where bucket_counts is
    {"favorite": [...], "good": [...], "neutral": [...], "poor": [...], "unrated": [...]}.
    """
    values = [
        (r[field], r.get("surf_condition_rating"), r.get("favorite", False))
        for r in records
        if r.get(field) is not None
    ]
    if not values:
        return [], {b: [] for b in _BUCKETS}, None, None

    raw_vals = [v for v, _, _ in values]
    v_min = bin_min if bin_min is not None else min(raw_vals)
    v_max = bin_max if bin_max is not None else max(raw_vals)
    if v_min == v_max:
        buckets = {b: [0] for b in _BUCKETS}
        for _, rating, fav in values:
            bucket = "favorite" if fav else _rating_bucket(rating)
            buckets[bucket][0] += 1
        return [round(v_min, 2)], buckets, v_min, v_max

    bin_width = (v_max - v_min) / num_bins
    centers = [round(v_min + (i + 0.5) * bin_width, 2) for i in range(num_bins)]
    buckets = {b: [0] * num_bins for b in _BUCKETS}

    for v, rating, fav in values:
        idx = min(max(int((v - v_min) / bin_width), 0), num_bins - 1)
        bucket = "favorite" if fav else _rating_bucket(rating)
        buckets[bucket][idx] += 1

    return centers, buckets, v_min, v_max


def _bin_circular_by_rating(records, field, num_sectors=_NUM_SECTORS):
    """Bin circular direction values by rating bucket.

    Returns (angles, bucket_counts) where angles is the list of sector center
    degrees and bucket_counts is {"favorite": [...], "good": [...], ...}.
    """
    sector_width = 360.0 / num_sectors
    half = sector_width / 2.0
    angles = [i * sector_width for i in range(num_sectors)]
    buckets = {b: [0] * num_sectors for b in _BUCKETS}

    for r in records:
        v = r.get(field)
        if v is None:
            continue
        idx = int(((v + half) % 360) / sector_width) % num_sectors
        fav = r.get("favorite", False)
        bucket = "favorite" if fav else _rating_bucket(r.get("surf_condition_rating"))
        buckets[bucket][idx] += 1

    return angles, buckets


def _collect_log_weather(spot, user):
    """Collect nearest weather record per log entry (session or spot check).

    Matches each SurfSession and SurfSpotCheck to the single closest WeatherData
    record within _MAX_MATCH_HOURS.  Uses a single bulk query for weather data
    instead of per-entry queries.
    Returns list of dicts with weather field values, source_type, favorite, and
    surf_condition_rating.
    """
    from bisect import bisect_left
    from datetime import timedelta
    from itertools import chain

    sessions = spot.sessions.filter(user=user).order_by("datetime")
    spot_checks = SurfSpotCheck.objects.filter(surfspot=spot, user=user).order_by(
        "datetime"
    )

    entries = list(
        chain(
            ((s, "session") for s in sessions),
            ((c, "spot_check") for c in spot_checks),
        )
    )
    if not entries:
        return []

    max_delta = timedelta(hours=_MAX_MATCH_HOURS)
    max_seconds = max_delta.total_seconds()

    # Bulk-fetch all weather data in the full time range (one query)
    all_datetimes = [e.datetime for e, _ in entries]
    dt_min = min(all_datetimes) - max_delta
    dt_max = max(all_datetimes) + max_delta
    weather_qs = (
        WeatherData.objects.filter(
            surfspot=spot,
            datetime__gte=dt_min,
            datetime__lte=dt_max,
        )
        .order_by("datetime")
        .only("datetime", *_CHART_FIELDS)
    )
    weather_list = list(weather_qs)
    weather_times = [w.datetime for w in weather_list]

    results = []
    for entry, source_type in entries:
        # Binary search for closest weather record
        pos = bisect_left(weather_times, entry.datetime)
        nearest = None
        best_diff = max_seconds + 1
        for idx in (pos - 1, pos):
            if 0 <= idx < len(weather_list):
                diff = abs((weather_times[idx] - entry.datetime).total_seconds())
                if diff < best_diff:
                    best_diff = diff
                    nearest = weather_list[idx]

        if nearest is None or best_diff > max_seconds:
            continue

        record = {}
        has_data = False
        for field in _CHART_FIELDS:
            val = getattr(nearest, field, None)
            record[field] = val
            if val is not None:
                has_data = True

        if has_data:
            record["id"] = entry.id
            record["source_type"] = source_type
            record["favorite"] = (
                bool(entry.favorite) if source_type == "session" else False
            )
            record["surf_condition_rating"] = entry.surf_condition_rating
            record["entry_datetime"] = entry.datetime
            # Enrich sessions with tracking metrics
            if source_type == "session":
                for gfield in _TRACKING_FIELDS:
                    val = getattr(entry, gfield, None)
                    if gfield == "session_time" and val is not None:
                        val = val.total_seconds() / 60.0  # convert to minutes
                    record[gfield] = val
            results.append(record)

    # Enrich with tide data (batch lookup)
    from .tide_scoring import lookup_tide_at_datetime

    for record in results:
        dt = record.pop("entry_datetime", None)
        if dt:
            height, phase = lookup_tide_at_datetime(spot.id, dt)
            record["tide_height"] = height
            record["tide_phase"] = phase
        else:
            record["tide_height"] = None
            record["tide_phase"] = None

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
    session_means = _collect_log_weather(spot, user)
    if not session_means:
        return None

    if prefs is None:
        prefs = UserSurfSpotPreferences.objects.filter(user=user, spot=spot).first()

    session_count = sum(1 for s in session_means if s["source_type"] == "session")
    fav_count = sum(1 for s in session_means if s["favorite"])
    spot_check_count = sum(1 for s in session_means if s["source_type"] == "spot_check")

    def _extract(field):
        return [s[field] for s in session_means if s[field] is not None]

    def _pref_val(field_name):
        if prefs is None:
            return None
        return getattr(prefs, field_name, None)

    def _build_histogram(
        field, best_min_field, best_max_field, unit, bin_min=None, bin_max=None
    ):
        all_vals = _extract(field)
        if not all_vals:
            return None
        centers, counts, _, _ = _bin_linear_by_rating(
            session_means, field, num_bins=10, bin_min=bin_min, bin_max=bin_max
        )
        return {
            "bin_centers": centers,
            "counts": counts,
            "best_min": _pref_val(best_min_field) if best_min_field else None,
            "best_max": _pref_val(best_max_field) if best_max_field else None,
            "unit": unit,
        }

    def _build_polar(field, best_min_field, best_max_field):
        all_vals = _extract(field)
        if not all_vals:
            return None
        angles, counts = _bin_circular_by_rating(session_means, field)
        return {
            "angles": angles,
            "counts": counts,
            "best_min": _pref_val(best_min_field) if best_min_field else None,
            "best_max": _pref_val(best_max_field) if best_max_field else None,
        }

    def _build_scatter(x_field, y_field, x_label, y_label, best_pref_fields=None):
        """Build scatter data with flat parallel arrays.

        best_pref_fields: optional dict with keys x_min, x_max, y_min, y_max
        mapping to pref field names.
        """
        sx, sy = [], []
        s_id, s_source, s_rating, s_fav = [], [], [], []
        for s in session_means:
            if s[x_field] is None or s[y_field] is None:
                continue
            sx.append(round(s[x_field], 2))
            sy.append(round(s[y_field], 2))
            s_id.append(s["id"])
            s_source.append(s["source_type"])
            s_rating.append(s["surf_condition_rating"])
            s_fav.append(s["favorite"])
        if not sx:
            return None

        best_rect = None
        if (
            best_pref_fields
            and prefs
            and all(
                getattr(prefs, f, None) is not None for f in best_pref_fields.values()
            )
        ):
            best_rect = {k: getattr(prefs, f) for k, f in best_pref_fields.items()}

        return {
            "x": sx,
            "y": sy,
            "id": s_id,
            "source_type": s_source,
            "rating": s_rating,
            "favorite": s_fav,
            "best_rect": best_rect,
            "x_label": x_label,
            "y_label": y_label,
        }

    def _add_tide_ticks(hist_data):
        if hist_data is None:
            return None
        hist_data["tick_vals"] = [0.1, 0.25, 0.5, 0.75, 0.9]
        hist_data["tick_text"] = ["Low", "Low-Mid", "Mid", "Mid-High", "High"]
        return hist_data

    def _build_bubble_scatter(
        x_field, y_field, x_label, y_label, best_pref_fields=None
    ):
        """Build bubble scatter data for sessions with tracking metrics.

        Like _build_scatter but only includes sessions (not spot checks) and
        adds parallel arrays for each tracking metric so the frontend can switch
        bubble size without re-fetching.
        """
        sx, sy = [], []
        s_id, s_rating, s_fav = [], [], []
        tracking_arrays = {gf: [] for gf in _TRACKING_FIELDS}

        has_any_tracking = False
        for s in session_means:
            if s["source_type"] != "session":
                continue
            if s.get(x_field) is None or s.get(y_field) is None:
                continue
            sx.append(round(s[x_field], 2))
            sy.append(round(s[y_field], 2))
            s_id.append(s["id"])
            s_rating.append(s["surf_condition_rating"])
            s_fav.append(s["favorite"])
            for gf in _TRACKING_FIELDS:
                val = s.get(gf)
                tracking_arrays[gf].append(val)
                if val is not None:
                    has_any_tracking = True

        if not sx or not has_any_tracking:
            return None

        best_rect = None
        if (
            best_pref_fields
            and prefs
            and all(
                getattr(prefs, f, None) is not None for f in best_pref_fields.values()
            )
        ):
            best_rect = {k: getattr(prefs, f) for k, f in best_pref_fields.items()}

        result = {
            "x": sx,
            "y": sy,
            "id": s_id,
            "rating": s_rating,
            "favorite": s_fav,
            "best_rect": best_rect,
            "x_label": x_label,
            "y_label": y_label,
        }
        for gf in _TRACKING_FIELDS:
            result[gf] = tracking_arrays[gf]
        return result

    swell_scatter = _build_scatter(
        "swell_wave_period",
        "swell_wave_height",
        "Period (s)",
        "Height (m)",
        best_pref_fields={
            "x_min": "best_swell_wave_period_min",
            "x_max": "best_swell_wave_period_max",
            "y_min": "best_swell_size_min",
            "y_max": "best_swell_size_max",
        },
    )

    wind_scatter = _build_scatter(
        "wind_direction",
        "wind_speed",
        "Direction (\u00b0)",
        "Speed (km/h)",
        best_pref_fields={
            "x_min": "best_wind_direction_min",
            "x_max": "best_wind_direction_max",
            "y_min": "best_wind_speed_min",
            "y_max": "best_wind_speed_max",
        },
    )

    tide_scatter = _build_scatter(
        "tide_height",
        "swell_wave_height",
        "Tide Height (m)",
        "Swell Height (m)",
        best_pref_fields={
            "x_min": "best_sea_level_min",
            "x_max": "best_sea_level_max",
            "y_min": "best_swell_size_min",
            "y_max": "best_swell_size_max",
        },
    )

    tracking_swell_bubble = _build_bubble_scatter(
        "swell_wave_period",
        "swell_wave_height",
        "Period (s)",
        "Height (m)",
        best_pref_fields={
            "x_min": "best_swell_wave_period_min",
            "x_max": "best_swell_wave_period_max",
            "y_min": "best_swell_size_min",
            "y_max": "best_swell_size_max",
        },
    )

    tracking_wind_bubble = _build_bubble_scatter(
        "wind_direction",
        "wind_speed",
        "Direction (\u00b0)",
        "Speed (km/h)",
        best_pref_fields={
            "x_min": "best_wind_direction_min",
            "x_max": "best_wind_direction_max",
            "y_min": "best_wind_speed_min",
            "y_max": "best_wind_speed_max",
        },
    )

    has_tracking_data = (
        tracking_swell_bubble is not None or tracking_wind_bubble is not None
    )

    return {
        "swell_height": _build_histogram(
            "swell_wave_height", "best_swell_size_min", "best_swell_size_max", "m"
        ),
        "swell_direction": _build_polar(
            "swell_wave_direction",
            "best_swell_direction_min",
            "best_swell_direction_max",
        ),
        "swell_scatter": swell_scatter,
        "wind_gust": _build_histogram("gust", None, None, "km/h"),
        "wind_direction": _build_polar(
            "wind_direction", "best_wind_direction_min", "best_wind_direction_max"
        ),
        "wind_scatter": wind_scatter,
        "tide_phase": _add_tide_ticks(
            _build_histogram(
                "tide_phase",
                "best_tide_phase_min",
                "best_tide_phase_max",
                "",
                bin_min=0.0,
                bin_max=1.0,
            )
        ),
        "tide_scatter": tide_scatter,
        "tracking_swell_bubble": tracking_swell_bubble,
        "tracking_wind_bubble": tracking_wind_bubble,
        "has_tracking_data": has_tracking_data,
        "session_count": session_count,
        "fav_count": fav_count,
        "spot_check_count": spot_check_count,
    }


# --- Derive preferences from session history ---

MIN_OBSERVATIONS_FOR_SUGGEST = 5
MIN_SPOT_CHECK_RATING_FOR_SUGGEST = 4
_PERCENTILE_LOW = 25
_PERCENTILE_HIGH = 75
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


def _is_positive_observation(record):
    """Check if a weather-matched record is a positive observation for preferences.

    Sessions are positive unless surf_condition_rating <= 3 (unrated sessions
    are still positive — user chose to surf without expressing dissatisfaction).
    Spot checks are positive only if surf_condition_rating >= threshold.
    """
    if record["source_type"] == "session":
        rating = record.get("surf_condition_rating")
        if rating is not None and rating <= 3:
            return False
        return True
    return (
        record.get("surf_condition_rating") or 0
    ) >= MIN_SPOT_CHECK_RATING_FOR_SUGGEST


def derive_spot_preferences(spot, user):
    """Derive preference suggestions from positive observations using P25-P75 ranges.

    Positive observations = sessions with rating >= 4 or unrated + spot checks
    with rating >= 4. Sessions rated <= 3 are excluded.
    Returns dict of suggested field values, or None if insufficient positive data.

    Note: Tide phase and sea level height are excluded from derivation.
    Tide phase at session time is near-uniformly distributed (surfers go when
    their schedule allows), so percentile-based derivation always converges to
    "mid" and is statistically meaningless. Users set best_tide manually.
    See NB25 for analysis.
    """
    all_weather = _collect_log_weather(spot, user)
    session_weather = [r for r in all_weather if _is_positive_observation(r)]
    if len(session_weather) < MIN_OBSERVATIONS_FOR_SUGGEST:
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

    # Tide phase and sea level height are NOT derived here.
    # Tide phase at session time is near-uniformly distributed, making
    # percentile-based derivation meaningless (always converges to "mid").
    # Users set best_tide manually. See NB25 for analysis.

    return prefs if prefs else None


def _compute_tracking_stats(spot, user):
    """Compute min/max/median for tracking metrics across sessions at a spot.

    Returns dict with keys like total_waves_min, total_waves_max, total_waves_median,
    or None if no sessions have any tracking data.
    Median is computed in Python (works on both PostgreSQL and SQLite).
    """
    from ..models import SurfSession

    rows = list(
        SurfSession.objects.filter(surfspot=spot, user=user).values_list(
            *_TRACKING_FIELDS, named=True
        )
    )
    if not rows:
        return None

    result = {}
    has_data = False
    for f in _TRACKING_FIELDS:
        vals = sorted(v for row in rows if (v := getattr(row, f)) is not None)
        if not vals:
            result[f"{f}_min"] = None
            result[f"{f}_max"] = None
            result[f"{f}_median"] = None
            continue
        has_data = True
        result[f"{f}_min"] = vals[0]
        result[f"{f}_max"] = vals[-1]
        n = len(vals)
        if n % 2 == 1:
            result[f"{f}_median"] = vals[n // 2]
        else:
            result[f"{f}_median"] = (vals[n // 2 - 1] + vals[n // 2]) / 2

    # Convert session_time (timedelta) to minutes
    for suffix in ("_min", "_max", "_median"):
        key = f"session_time{suffix}"
        val = result.get(key)
        if val is not None:
            result[key] = val.total_seconds() / 60.0

    return result if has_data else None


def get_suggest_threshold_context(spot, user):
    """Compute CTA threshold context for auto-suggest.

    Uses the same logic as ``derive_spot_preferences`` — positive observations
    are sessions (unless rated <= 3) plus spot checks rated >= threshold.
    """
    all_weather = _collect_log_weather(spot, user)
    positive_count = sum(1 for r in all_weather if _is_positive_observation(r))
    return {
        "positive_observation_count": positive_count,
        "min_observations_for_suggest": MIN_OBSERVATIONS_FOR_SUGGEST,
        "observations_until_suggest": max(
            0, MIN_OBSERVATIONS_FOR_SUGGEST - positive_count
        ),
    }


def get_insights_tab_context(spot, user):
    """Assemble context for the spot Insights tab partial."""
    from ..utils import get_spot_timezone

    spot_tz = get_spot_timezone(spot)
    prefs = UserSurfSpotPreferences.for_user_spot(user, spot)
    session_stats = spot.session_stats_set.filter(user=user).first()
    chart_data = get_session_condition_chart_data(spot, user, prefs=prefs)
    session_count = spot.sessions.filter(user=user).count()
    spot_check_count = SurfSpotCheck.objects.filter(surfspot=spot, user=user).count()

    from .scoring import DEFAULT_WEIGHTS

    weight_display = {k: round(getattr(prefs, f"weight_{k}")) for k in DEFAULT_WEIGHTS}
    tracking_stats = _compute_tracking_stats(spot, user)

    return {
        "spot": spot,
        "spot_tz": spot_tz,
        "prefs": prefs,
        "session_stats": session_stats,
        "tracking_stats": tracking_stats,
        "session_count": session_count,
        "spot_check_count": spot_check_count,
        **get_suggest_threshold_context(spot, user),
        "chart_data": chart_data,
        "weight_display": weight_display,
    }
