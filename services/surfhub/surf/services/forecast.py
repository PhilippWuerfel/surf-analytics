"""Forecast data assembly and staleness management."""

from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from surf.schemas import ForecastDay, ForecastHour, PreferenceRange
from surfhub.units import convert_value, get_units_for_fields, resolve_wind_speed_unit
from weather.schemas import TidalInfo, TideExtreme, TidePoint
from weather.services import weather_service_manager
from weather.sun import get_sun_times_local
from weather.tasks import fetch_forecast_for_spot

from ..models import UserSurfSpotPreferences
from ..utils import get_spot_timezone
from .scoring import has_complete_preferences, preference_score
from .tide_scoring import compute_tide_phase, interpolate_tide_height

FORECAST_STALE_HOURS = 4


def _get_spring_tidal_range(spot):
    """Compute theoretical spring tidal range from harmonic constituents.

    Spring range = 2 * (M2_amplitude + S2_amplitude), the maximum possible
    tidal range when lunar and solar tides align.
    """
    try:
        constituents = spot.tide_constants.data
    except Exception:
        return None
    m2 = constituents.get("m2")
    s2 = constituents.get("s2")
    if not m2 or not s2:
        return None
    m2_amp = abs(complex(*m2))
    s2_amp = abs(complex(*s2))
    return 2 * (m2_amp + s2_amp) / 100  # cm -> m


def _classify_tidal_strength(tidal_range, spring_range):
    """Classify tidal strength as weak/moderate/strong relative to spring range."""
    if not spring_range or spring_range <= 0:
        return None
    ratio = tidal_range / spring_range
    if ratio < 0.5:
        return "weak"
    elif ratio < 0.8:
        return "moderate"
    return "strong"


def get_tide_data(spot, target_date, spot_tz):
    """Get tide predictions for a target day.

    Returns (tide_points, tide_extremes, tidal_info) where:
    - tide_points: [{hour: float, height: float}, ...] (~144 per day)
    - tide_extremes: [{type: "high"|"low", hour: float, height: float, time_label: str}, ...]
    - tidal_info: {tidal_range: float, tidal_strength: str} or {}
    """
    from weather.models import TidePrediction

    spot_id = getattr(spot, "id", None)
    if not isinstance(spot_id, int):
        return [], [], None, [], []

    day_start_local = datetime(
        target_date.year, target_date.month, target_date.day, tzinfo=spot_tz
    )
    day_end_local = day_start_local + timedelta(days=1)
    day_start_utc = day_start_local.astimezone(ZoneInfo("UTC"))
    day_end_utc = day_end_local.astimezone(ZoneInfo("UTC"))

    # ±6h buffer to capture extremes near day boundaries (needed for phase computation)
    buffer = timedelta(hours=6)
    predictions = TidePrediction.objects.filter(
        surfspot_id=spot_id,
        datetime__gte=day_start_utc - buffer,
        datetime__lt=day_end_utc + buffer,
    ).order_by("datetime")

    # Separate display data (day only) from buffered data (for phase computation)
    tide: list[TidePoint] = []
    tide_extremes: list[TideExtreme] = []
    tide_points_buffered: list[TidePoint] = []
    tide_extremes_buffered: list[TideExtreme] = []
    for p in predictions:
        local_dt = p.datetime.astimezone(spot_tz)
        # Hours relative to day start (can be negative or >24 for buffer)
        offset_seconds = (local_dt - day_start_local).total_seconds()
        hour_offset = offset_seconds / 3600
        height = round(p.height, 4)
        point = TidePoint(hour=round(hour_offset, 2), height=height)
        tide_points_buffered.append(point)

        extreme: TideExtreme | None = None
        if p.is_high or p.is_low:
            extreme = TideExtreme(
                type="high" if p.is_high else "low",
                hour=round(hour_offset, 2),
                height=height,
                time_label=local_dt.strftime("%H:%M"),
            )
            tide_extremes_buffered.append(extreme)

        # Only include points within the day for frontend display
        in_day = 0 <= hour_offset < 24
        if in_day:
            tide.append(point)
            if extreme:
                tide_extremes.append(extreme)

    # Compute tidal range and strength from buffered extremes
    tidal_info: TidalInfo | None = None
    highs = [e.height for e in tide_extremes_buffered if e.type == "high"]
    lows = [e.height for e in tide_extremes_buffered if e.type == "low"]
    if highs and lows:
        tidal_range = max(highs) - min(lows)
        spring_range = _get_spring_tidal_range(spot)
        strength = _classify_tidal_strength(tidal_range, spring_range)
        tidal_info = TidalInfo(
            tidal_range=round(tidal_range, 2), tidal_strength=strength
        )

    return tide, tide_extremes, tidal_info, tide_points_buffered, tide_extremes_buffered


def weather_data_to_row(wd, spot_tz: ZoneInfo) -> dict:
    """Convert a WeatherData instance to a scoring-compatible dict.

    Shared by forecast serialization and trip planner scoring.
    """
    local_dt = wd.datetime.astimezone(spot_tz)
    return {
        "hour": local_dt.hour,
        "time_label": local_dt.strftime("%H:%M"),
        "swell_height": wd.swell_wave_height,
        "swell_direction": wd.swell_wave_direction,
        "swell_period": wd.swell_wave_period,
        "secondary_swell_height": wd.secondary_swell_wave_height,
        "secondary_swell_direction": wd.secondary_swell_wave_direction,
        "secondary_swell_period": wd.secondary_swell_wave_period,
        "wind_speed": wd.wind_speed,
        "wind_direction": wd.wind_direction,
        "gust": wd.gust,
        "air_temperature": wd.air_temperature,
        "water_temperature": wd.sea_surface_temperature,
        "sea_level": wd.sea_level_height_msl,
        "tide_height": None,  # injected later
        "tide_phase": None,  # injected later
    }


def inject_tide_into_hours(
    hour_dicts: list[dict],
    spot,
    target_date: date,
    spot_tz: ZoneInfo,
) -> tuple[list[TidePoint], list[TideExtreme], TidalInfo | None]:
    """Inject tide height and phase into hour dicts (in-place).

    Returns ``(tide, tide_extremes, tidal_info)`` for display use.
    """
    tide, tide_extremes, tidal_info, tide_buf, extremes_buf = get_tide_data(
        spot, target_date, spot_tz
    )
    for h in hour_dicts:
        height = interpolate_tide_height(h["hour"], tide_buf)
        h["tide_height"] = height
        h["tide_phase"] = compute_tide_phase(height, extremes_buf, h["hour"])
    return tide, tide_extremes, tidal_info


def score_hours(hour_dicts: list[dict], prefs: UserSurfSpotPreferences) -> None:
    """Score each hour dict with preference_score (in-place).

    Sets ``h["pref_score"]`` for each hour. Uses None if prefs are incomplete.
    """
    if has_complete_preferences(prefs):
        for h in hour_dicts:
            s = preference_score(h, prefs)
            h["pref_score"] = round(s, 3) if s is not None else None
    else:
        for h in hour_dicts:
            h["pref_score"] = None


def serialize_forecast_day(
    forecast_hours, prefs, spot, spot_tz, unit_system, target_date, wind_speed_unit=""
):
    """Serialize a single day's hourly forecast + preferences for the conditionsViz JS component.

    Args:
        forecast_hours: WeatherData queryset/list for the day
        prefs: UserSurfSpotPreferences instance
        spot: SurfSpot instance
        spot_tz: ZoneInfo timezone for the spot
        unit_system: "metric" or "imperial"
        target_date: date object for the target day
        wind_speed_unit: resolved wind speed unit key (e.g. "knots")

    Returns dict with hours, prefs, sun times, and metadata.

    """
    # Build hour dicts first (tide + score injected before converting to models)
    hour_dicts: list[dict] = []
    for wd in forecast_hours:
        local_dt = wd.datetime.astimezone(spot_tz)
        if local_dt.date() != target_date:
            continue
        hour_dicts.append(weather_data_to_row(wd, spot_tz))

    hour_dicts.sort(key=lambda h: h["hour"])

    tide, tide_extremes, tidal_info = inject_tide_into_hours(
        hour_dicts, spot, target_date, spot_tz
    )
    sun = get_sun_times_local(spot.latitude, spot.longitude, target_date, spot_tz)
    score_hours(hour_dicts, prefs)

    def _pref(field_name, value):
        if value is None:
            return None
        return convert_value(float(value), field_name, unit_system, wind_speed_unit)

    # Convert to typed models
    hours: list[ForecastHour] = [ForecastHour(**h) for h in hour_dicts]

    now_local = timezone.now().astimezone(spot_tz)
    is_today = target_date == now_local.date()

    # Build unit labels for the JS chart component
    _viz_fields = [
        "swell_height",
        "swell_period",
        "wind_speed",
        "gust",
        "air_temperature",
        "water_temperature",
        "sea_level",
    ]
    viz_units = get_units_for_fields(_viz_fields, unit_system, wind_speed_unit)

    return ForecastDay(
        hours=hours,
        tide=tide,
        tide_extremes=tide_extremes,
        tidal_range=tidal_info.tidal_range if tidal_info else None,
        tidal_strength=tidal_info.tidal_strength if tidal_info else None,
        is_today=is_today,
        day_label=target_date.strftime("%a - %d.%m"),
        tz_label=now_local.strftime("%Z") or str(spot_tz),
        now_hour=(now_local.hour + now_local.minute / 60) if is_today else 12,
        now_time_label=now_local.strftime("%H:%M") if is_today else "",
        units=viz_units,
        prefs=PreferenceRange(
            swell_dir_min=prefs.best_swell_direction_min,
            swell_dir_max=prefs.best_swell_direction_max,
            swell_size_min=_pref("swell_size", prefs.best_swell_size_min),
            swell_size_max=_pref("swell_size", prefs.best_swell_size_max),
            swell_period_min=prefs.best_swell_wave_period_min,
            swell_period_max=prefs.best_swell_wave_period_max,
            wind_dir_min=prefs.best_wind_direction_min,
            wind_dir_max=prefs.best_wind_direction_max,
            wind_speed_min=_pref("wind_speed", prefs.best_wind_speed_min),
            wind_speed_max=_pref("wind_speed", prefs.best_wind_speed_max),
            tide=prefs.best_tide,
        ),
        sunrise_hour=sun.sunrise_hour,
        sunset_hour=sun.sunset_hour,
        sunrise_label=sun.sunrise_label,
        sunset_label=sun.sunset_label,
    )


def ensure_forecast_fresh(spot, hours=168):
    """Check forecast staleness and trigger background fetch if needed.

    Returns True if forecast was stale and a refresh was triggered.
    """
    data_age_limit = timezone.now() - timedelta(hours=FORECAST_STALE_HOURS)
    is_stale = (
        not spot.last_forecast_update or spot.last_forecast_update < data_age_limit
    )
    if is_stale:
        fetch_forecast_for_spot.delay(spot.id, hours=hours)
        return True
    return False


def get_spot_detail_forecast_context(spot, user):
    """Assemble forecast context for spot detail page.

    Returns dict with forecast_json, forecast_days, today_iso, spot_tz, and is_stale.
    """
    spot_tz = get_spot_timezone(spot)
    now_local = timezone.now().astimezone(spot_tz)
    today = now_local.date()
    wsu = resolve_wind_speed_unit(
        user.preferred_units, getattr(user, "preferred_wind_speed_unit", "")
    )

    # Fetch only today's forecast (24h) for initial render
    day_start_local = datetime(today.year, today.month, today.day, tzinfo=spot_tz)
    day_start_utc = day_start_local.astimezone(ZoneInfo("UTC"))

    today_forecast = weather_service_manager.get_forecast_from_db(
        spot,
        forecast_start=day_start_utc,
        hours=24,
        start_midnight=False,
        units=user.preferred_units,
        wind_speed_unit=wsu,
    )

    # Check staleness
    data_age_limit = timezone.now() - timedelta(hours=FORECAST_STALE_HOURS)
    is_stale = (
        not spot.last_forecast_update or spot.last_forecast_update < data_age_limit
    )
    forecast_incomplete = not today_forecast or len(today_forecast) < 24

    if forecast_incomplete or is_stale:
        fetch_forecast_for_spot.delay(spot.id, hours=168)

    prefs = UserSurfSpotPreferences.for_user_spot(user, spot)

    forecast_json = serialize_forecast_day(
        today_forecast, prefs, spot, spot_tz, user.preferred_units, today, wsu
    )

    # Generate day pills for 7-day selector
    forecast_days = []
    for i in range(7):
        d = today + timedelta(days=i)
        label = "Today" if i == 0 else d.strftime("%a %-d")
        forecast_days.append({"iso": d.isoformat(), "label": label, "is_today": i == 0})

    return {
        "spot_tz": spot_tz,
        "prefs": prefs,
        "forecast_json": json.dumps(forecast_json.model_dump()),
        "forecast_days": forecast_days,
        "today_iso": today.isoformat(),
        "has_data": bool(today_forecast),
        "is_stale": forecast_incomplete or is_stale,
    }


def get_forecast_day_context(spot, day_date_str, user, highlights=None):
    """Assemble context for a specific forecast day partial.

    Args:
        spot: SurfSpot instance
        day_date_str: date string in YYYY-MM-DD format
        user: User instance
        highlights: optional list of highlight band dicts for conditionsViz

    Returns dict with forecast_json, has_data, and spot_tz.

    """
    target_date = datetime.strptime(day_date_str, "%Y-%m-%d").date()
    spot_tz = get_spot_timezone(spot)
    wsu = resolve_wind_speed_unit(
        user.preferred_units, getattr(user, "preferred_wind_speed_unit", "")
    )

    day_start_local = datetime(
        target_date.year, target_date.month, target_date.day, tzinfo=spot_tz
    )
    day_start_utc = day_start_local.astimezone(ZoneInfo("UTC"))

    forecast = weather_service_manager.get_forecast_from_db(
        spot,
        forecast_start=day_start_utc,
        hours=24,
        start_midnight=False,
        units=user.preferred_units,
        wind_speed_unit=wsu,
    )

    prefs = UserSurfSpotPreferences.for_user_spot(user, spot)

    forecast_data = serialize_forecast_day(
        forecast, prefs, spot, spot_tz, user.preferred_units, target_date, wsu
    )

    forecast_dict = forecast_data.model_dump()
    if highlights:
        forecast_dict["highlights"] = highlights

    return {
        "forecast_json": json.dumps(forecast_dict),
        "has_data": bool(forecast),
        "spot_tz": spot_tz,
    }
