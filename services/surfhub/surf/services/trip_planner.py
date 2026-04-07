"""Trip planner — spatial search, multi-spot scoring, and day aggregation."""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from django.db.models import F, FloatField, QuerySet, Value
from django.db.models.functions import ACos, Cos, Radians, Sin

from surf.schemas import TripDayCell, TripSpotResult
from weather.sun import get_sun_times_local

from ..utils import get_spot_timezone
from .forecast import inject_tide_into_hours, weather_data_to_row
from .queries import visible_spots
from .scoring import baseline_surfability, has_complete_preferences, preference_score

if TYPE_CHECKING:
    from django.contrib.auth.models import AbstractUser

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

EARTH_RADIUS_KM = 6371.0

# Score threshold for "good" hours shown in best_hours ranges.
# Note: distinct from the display color thresholds (0.7/0.4) defined in
# chart-colors.js (WC.scoreGoodThreshold/scoreFairThreshold) and plan_results.html.
GOOD_HOUR_THRESHOLD = 0.5


# ---------------------------------------------------------------------------
# Spatial helpers
# ---------------------------------------------------------------------------


def haversine_annotation(center_lat: float, center_lng: float):
    """Spherical Law of Cosines distance annotation (km).

    Annotates each spot with ``distance_km`` based on lat/lon fields.
    Accurate enough for distances > 1 km (our minimum radius is 50 km).
    """
    lat1 = Radians(Value(center_lat, output_field=FloatField()))
    lng1 = Radians(Value(center_lng, output_field=FloatField()))
    lat2 = Radians(F("latitude"))
    lng2 = Radians(F("longitude"))

    return EARTH_RADIUS_KM * ACos(
        Cos(lat1) * Cos(lat2) * Cos(lng2 - lng1) + Sin(lat1) * Sin(lat2),
        output_field=FloatField(),
    )


def find_spots_in_radius(
    user: AbstractUser,
    center_lat: float,
    center_lng: float,
    radius_km: float,
) -> QuerySet:
    """Return visible spots within *radius_km* of (*center_lat*, *center_lng*).

    Uses Haversine annotation at the SQL level (no PostGIS required).
    Results are annotated with ``distance_km`` and ordered by distance.
    """
    return (
        visible_spots(user)
        .annotate(distance_km=haversine_annotation(center_lat, center_lng))
        .filter(distance_km__lte=radius_km)
        .order_by("distance_km")
    )


# ---------------------------------------------------------------------------
# Day aggregation
# ---------------------------------------------------------------------------


def _find_best_hours_label(good_hours: list[int]) -> str | None:
    """Format consecutive good hours as time range strings.

    Examples: "7:00–11:00", "6:00–9:00, 14:00–16:00".
    Returns None when *good_hours* is empty.
    """
    if not good_hours:
        return None
    good_hours = sorted(good_hours)
    ranges: list[tuple[int, int]] = []
    start = prev = good_hours[0]
    for h in good_hours[1:]:
        if h == prev + 1:
            prev = h
        else:
            ranges.append((start, prev))
            start = prev = h
    ranges.append((start, prev))
    parts = [f"{s}:00–{e + 1}:00" for s, e in ranges]
    return ", ".join(parts)


def aggregate_day_scores(
    hourly_scores: list[tuple[int, float | None]],
    sunrise_hour: float,
    sunset_hour: float,
    target_date: date,
) -> TripDayCell:
    """Aggregate hourly scores into a single day cell.

    Considers only the daylight window (sunrise - 1h to sunset + 1h).
    """
    window_start = max(0, sunrise_hour - 1)
    window_end = min(23, sunset_hour + 1)

    daylight = [
        (h, s)
        for h, s in hourly_scores
        if s is not None and window_start <= h <= window_end
    ]

    day_label = target_date.strftime("%a %-d")

    if not daylight:
        return TripDayCell(date=target_date.isoformat(), day_label=day_label)

    best_hour = max(daylight, key=lambda x: x[1])[0]
    avg_score = sum(s for _, s in daylight) / len(daylight)
    good_hours = sorted(h for h, s in daylight if s >= GOOD_HOUR_THRESHOLD)
    best_hours = _find_best_hours_label(good_hours)

    # Best consecutive 2+ hour surfable window average.
    # A "surfable window" is a run of consecutive hours scoring >= threshold.
    sorted_dl = sorted(daylight, key=lambda x: x[0])
    runs: list[list[tuple[int, float]]] = []
    current_run: list[tuple[int, float]] = []
    for hour, score in sorted_dl:
        if score >= GOOD_HOUR_THRESHOLD:
            if current_run and hour != current_run[-1][0] + 1:
                runs.append(current_run)
                current_run = []
            current_run.append((hour, score))
        else:
            if current_run:
                runs.append(current_run)
                current_run = []
    if current_run:
        runs.append(current_run)

    # For each run of 2+ surfable hours, find the best 2-hour sliding window
    valid_runs = [r for r in runs if len(r) >= 2]
    best_window = 0.0
    for run in valid_runs:
        for i in range(len(run) - 1):
            window_avg = (run[i][1] + run[i + 1][1]) / 2
            best_window = max(best_window, window_avg)
    if best_window > 0:
        best_score = best_window
    else:
        # No 2+ hour surfable window — fall back to daylight average
        best_score = avg_score

    return TripDayCell(
        date=target_date.isoformat(),
        day_label=day_label,
        best_score=round(best_score, 2),
        avg_score=round(avg_score, 2),
        best_hours=best_hours,
        best_hour=best_hour,
    )


# ---------------------------------------------------------------------------
# Multi-spot scoring
# ---------------------------------------------------------------------------


def score_spots_for_trip(
    spots: QuerySet,
    date_start: date,
    num_days: int,
    user: AbstractUser,
) -> tuple[list[TripSpotResult], list[TripSpotResult]]:
    """Score all spots across *num_days* starting from *date_start*.

    Returns ``(ranked, discover)`` where *ranked* contains spots with
    ``UserSurfSpotPreferences`` (scored with ``preference_score``) and
    *discover* contains spots without preferences (scored with
    ``baseline_surfability``).  Both lists are sorted by ``peak_score``
    descending.
    """
    from weather.models import WeatherData

    from ..models import UserSurfSpotPreferences

    spot_list = list(spots)
    if not spot_list:
        return [], []

    spot_ids = [s.id for s in spot_list]
    spot_map = {s.id: s for s in spot_list}

    # Batch-fetch preferences for all spots
    prefs_qs = UserSurfSpotPreferences.objects.filter(user=user, spot_id__in=spot_ids)
    prefs_by_spot: dict[int, UserSurfSpotPreferences] = {p.spot_id: p for p in prefs_qs}

    # Compute date range in UTC
    # Use a representative spot timezone for the overall range, then per-spot for precision
    dates = [date_start + timedelta(days=i) for i in range(num_days)]

    # Fetch all weather data in one batch (UTC range covering all days)
    utc_start = datetime(
        date_start.year, date_start.month, date_start.day, tzinfo=ZoneInfo("UTC")
    ) - timedelta(hours=14)  # buffer for timezone offsets
    utc_end = utc_start + timedelta(days=num_days + 1, hours=14)

    weather_qs = (
        WeatherData.objects.filter(
            surfspot_id__in=spot_ids,
            datetime__range=(utc_start, utc_end),
        )
        .order_by("surfspot_id", "datetime", "-created_at")
        .only(
            "surfspot_id",
            "datetime",
            "created_at",
            "swell_wave_height",
            "swell_wave_direction",
            "swell_wave_period",
            "secondary_swell_wave_height",
            "secondary_swell_wave_direction",
            "secondary_swell_wave_period",
            "wind_speed",
            "wind_direction",
            "gust",
            "air_temperature",
            "sea_surface_temperature",
            "sea_level_height_msl",
        )
    )

    # Group by spot and deduplicate by datetime (keep newest)
    weather_by_spot: dict[int, list] = defaultdict(list)
    seen: dict[tuple[int, datetime], bool] = {}
    for wd in weather_qs:
        key = (wd.surfspot_id, wd.datetime)
        if key not in seen:
            seen[key] = True
            weather_by_spot[wd.surfspot_id].append(wd)

    ranked: list[TripSpotResult] = []
    discover: list[TripSpotResult] = []

    for spot_id, spot in spot_map.items():
        spot_tz = get_spot_timezone(spot)
        prefs = prefs_by_spot.get(spot_id)
        has_prefs = has_complete_preferences(prefs)
        weather_rows_raw = weather_by_spot.get(spot_id, [])

        day_cells: list[TripDayCell] = []
        peak_score = 0.0

        for target_date in dates:
            # Convert weather data to scoring dicts for this day
            hour_rows = [
                weather_data_to_row(wd, spot_tz)
                for wd in weather_rows_raw
                if wd.datetime.astimezone(spot_tz).date() == target_date
            ]
            # Deduplicate by hour (keep first = newest due to ordering)
            seen_hours: set[int] = set()
            unique_rows: list[dict] = []
            for row in hour_rows:
                if row["hour"] not in seen_hours:
                    seen_hours.add(row["hour"])
                    unique_rows.append(row)
            hour_rows = sorted(unique_rows, key=lambda r: r["hour"])

            # Inject tide data
            inject_tide_into_hours(hour_rows, spot, target_date, spot_tz)

            # Get sun times
            sun = get_sun_times_local(
                spot.latitude, spot.longitude, target_date, spot_tz
            )
            sunrise_h = sun.sunrise_hour
            sunset_h = sun.sunset_hour

            # Score each hour
            hourly_scores: list[tuple[int, float | None]] = []
            for row in hour_rows:
                if has_prefs:
                    score = preference_score(row, prefs)
                else:
                    score = baseline_surfability(row)
                hourly_scores.append((row["hour"], score))

            cell = aggregate_day_scores(hourly_scores, sunrise_h, sunset_h, target_date)
            day_cells.append(cell)
            if cell.best_score is not None and cell.best_score > peak_score:
                peak_score = cell.best_score

        distance_km = round(getattr(spot, "distance_km", 0), 1)
        result = TripSpotResult(
            spot_id=spot_id,
            spot_name=spot.name,
            region=spot.region or "",
            country=str(spot.country) if spot.country else "",
            distance_km=distance_km,
            days=day_cells,
            peak_score=round(peak_score, 2),
            has_prefs=has_prefs,
        )

        if has_prefs:
            ranked.append(result)
        else:
            discover.append(result)

    ranked.sort(key=lambda r: r.peak_score, reverse=True)
    discover.sort(key=lambda r: r.peak_score, reverse=True)
    return ranked, discover
