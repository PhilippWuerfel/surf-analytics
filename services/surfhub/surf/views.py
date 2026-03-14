import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

from surfhub.units import convert_value
from weather.services import weather_service_manager
from weather.sun import get_sun_times
from weather.tasks import fetch_forecast_for_spot

from .forms import (
    CSVUploadForm,
    SurfSessionForm,
    SurfSpotCheckForm,
    SurfSpotCreateForm,
    SurfSpotEditForm,
    UserSurfSpotPreferencesForm,
)
from .models import SurfSession, SurfSpot, SurfSpotCheck, UserSurfSpotPreferences
from .services import derive_spot_preferences, get_session_condition_chart_data
from .utils import get_spot_timezone, process_garmin_csv_upload_for_spot

User = get_user_model()


def _visible_spots(user):
    """Return queryset of spots visible to a user (own + public)."""
    return SurfSpot.objects.filter(Q(created_by=user) | Q(visibility="public"))


def _can_edit_spot(user, spot):
    """Check if user can edit a spot."""
    if spot.visibility == "public":
        return user.is_staff
    return spot.created_by == user


def _get_hourly_weather(spot, dt, duration_hours=0):
    """Fetch hourly weather data around a datetime for a spot.

    Returns (session_weather, hourly_weather) where session_weather is the
    closest data point to dt, and hourly_weather is the full timeline.
    """
    from weather.models import WeatherData

    # 1h before + duration + 1h after, capped at 5h total
    total_hours = 1 + duration_hours + 1
    if total_hours > 5:
        duration_hours = 3

    start_time = dt - timedelta(hours=1)
    end_time = dt + timedelta(hours=duration_hours + 1)

    weather_qs = WeatherData.objects.filter(
        surfspot=spot, datetime__range=(start_time, end_time)
    ).order_by("datetime")

    hourly_weather = []
    for wd in weather_qs:
        hourly_weather.append(
            {
                "datetime": wd.datetime,
                "primary_swell": {
                    "height": wd.swell_wave_height or 0,
                    "direction": wd.swell_wave_direction or 0,
                    "period": wd.swell_wave_period or 0,
                },
                "secondary_swell": {
                    "height": wd.secondary_swell_wave_height or 0,
                    "direction": wd.secondary_swell_wave_direction or 0,
                    "period": wd.secondary_swell_wave_period or 0,
                },
                "wind": {
                    "speed": wd.wind_speed or 0,
                    "direction": wd.wind_direction or 0,
                },
                "sea_level": wd.sea_level_height_msl or 0,
                "temperature": wd.air_temperature,
                "is_session_time": (
                    dt <= wd.datetime <= dt + timedelta(hours=duration_hours)
                ),
            }
        )

    closest = None
    if hourly_weather:
        closest = min(
            hourly_weather,
            key=lambda x: abs((x["datetime"] - dt).total_seconds()),
        )

    return closest, hourly_weather


@login_required
def home(request):
    """Home page: quick check cards + recent activity."""
    # Quick check spots: favorites first, then recent
    favorite_spots = list(
        SurfSpot.objects.filter(
            user_preferences__user=request.user,
            user_preferences__is_favorite=True,
        ).distinct()
    )
    seen_ids = {s.id for s in favorite_spots}

    recent_spot_ids = (
        SurfSession.objects.filter(user=request.user)
        .order_by("-datetime")
        .values_list("surfspot_id", flat=True)[:5]
    )
    recent_spots = SurfSpot.objects.filter(id__in=recent_spot_ids)
    for spot in recent_spots:
        if spot.id not in seen_ids:
            favorite_spots.append(spot)
            seen_ids.add(spot.id)

    quick_check_spots = favorite_spots

    # Recent activity: mixed sessions + checks
    recent_sessions = list(
        SurfSession.objects.filter(user=request.user)
        .select_related("surfspot")
        .order_by("-datetime")[:3]
    )
    recent_checks = list(
        SurfSpotCheck.objects.filter(user=request.user)
        .select_related("surfspot")
        .order_by("-datetime")[:3]
    )
    recent_activity = sorted(
        [{"type": "session", "obj": s, "datetime": s.datetime} for s in recent_sessions]
        + [{"type": "check", "obj": c, "datetime": c.datetime} for c in recent_checks],
        key=lambda x: x["datetime"],
        reverse=True,
    )[:5]

    context = {
        "quick_check_spots": quick_check_spots,
        "recent_activity": recent_activity,
        "nav_active": "home",
    }
    return render(request, "surf/home.html", context)


@login_required
def spot_list(request):
    """Display surf spots with persona-adaptive UI and live surf conditions."""
    spots = _visible_spots(request.user)

    # Get filter parameters from request (if any)
    name_filter = request.GET.get("name", "")
    region_filter = request.GET.get("region", "")
    country_filter = request.GET.get("country", "")
    visibility_filter = request.GET.get("visibility", "")
    sort_by = request.GET.get("sort", "name")  # Default to name

    # Apply filters
    if name_filter:
        spots = spots.filter(name__icontains=name_filter)
    if region_filter:
        spots = spots.filter(region__icontains=region_filter)
    if country_filter:
        spots = spots.filter(country__icontains=country_filter)
    if visibility_filter == "private":
        spots = spots.filter(visibility="private", created_by=request.user)
    elif visibility_filter == "public":
        spots = spots.filter(visibility="public")

    # Apply sorting
    valid_sort_fields = [
        "name",
        "-name",
        "region",
        "-region",
        "country",
        "-country",
        "created_at",
        "-created_at",
    ]
    if sort_by in valid_sort_fields:
        spots = spots.order_by(sort_by)
    else:
        spots = spots.order_by("name")

    # Annotate favorite status in a single query via subquery
    spots = spots.annotate(
        is_favorite=Exists(
            UserSurfSpotPreferences.objects.filter(
                spot=OuterRef("pk"), user=request.user, is_favorite=True
            )
        )
    )

    # Get all surf spot regions and countries for filter dropdowns
    all_visible = _visible_spots(request.user)
    all_regions = (
        all_visible.values_list("region", flat=True).distinct().order_by("region")
    )
    all_countries = (
        all_visible.values_list("country", flat=True).distinct().order_by("country")
    )

    is_filtered = bool(
        name_filter or region_filter or country_filter or visibility_filter
    )
    filtered_count = spots.count()
    total_spots = all_visible.count() if is_filtered else filtered_count

    context = {
        "spots": spots,
        "filtered_count": filtered_count,
        "total_spots": total_spots,
        "all_regions": all_regions,
        "all_countries": all_countries,
        "current_filters": {
            "name": name_filter,
            "region": region_filter,
            "country": country_filter,
            "visibility": visibility_filter,
            "sort": sort_by,
        },
        "user": request.user,
        "nav_active": "spots",
    }

    return render(request, "surf/spot_list.html", context)


@login_required
def spot_map(request):
    """Display interactive map of all surf spots with optional filtering."""
    spots = _visible_spots(request.user)

    name_filter = request.GET.get("name", "")
    region_filter = request.GET.get("region", "")
    country_filter = request.GET.get("country", "")

    if name_filter:
        spots = spots.filter(name__icontains=name_filter)
    if region_filter:
        spots = spots.filter(region__icontains=region_filter)
    if country_filter:
        spots = spots.filter(country__icontains=country_filter)

    spots = spots.annotate(
        is_favorite=Exists(
            UserSurfSpotPreferences.objects.filter(
                spot=OuterRef("pk"), user=request.user, is_favorite=True
            )
        )
    )

    all_visible = _visible_spots(request.user)
    all_regions = (
        all_visible.values_list("region", flat=True).distinct().order_by("region")
    )
    all_countries = (
        all_visible.values_list("country", flat=True).distinct().order_by("country")
    )

    context = {
        "spots": spots,
        "total_spots": spots.count(),
        "all_regions": all_regions,
        "all_countries": all_countries,
        "current_filters": {
            "name": name_filter,
            "region": region_filter,
            "country": country_filter,
        },
        "user": request.user,
        "nav_active": "map",
    }
    return render(request, "surf/spot_map.html", context)


def _serialize_day_forecast_json(
    forecast_hours, prefs, spot, spot_tz, unit_system, target_date
):
    """Serialize a single day's hourly forecast + preferences for the forecastViz JS component."""
    hours = []
    for wd in forecast_hours:
        local_dt = wd.datetime.astimezone(spot_tz)
        if local_dt.date() != target_date:
            continue
        hours.append(
            {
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
            }
        )

    sun_times = get_sun_times(spot.latitude, spot.longitude, target_date)
    sunrise = sun_times.get("sunrise")
    sunset = sun_times.get("sunset")
    sr_local = sunrise.astimezone(spot_tz) if sunrise else None
    ss_local = sunset.astimezone(spot_tz) if sunset else None

    # Convert prefs to user's unit system (prefs are always stored metric)
    def _pref(field_name, value):
        if value is None:
            return None
        return convert_value(float(value), field_name, unit_system)

    hours.sort(key=lambda h: h["hour"])

    now_local = timezone.now().astimezone(spot_tz)
    is_today = target_date == now_local.date()

    result = {
        "hours": hours,
        "is_today": is_today,
        "day_label": target_date.strftime("%a - %d.%m"),
        "tz_label": now_local.strftime("%Z") or str(spot_tz),
        "now_hour": (now_local.hour + now_local.minute / 60) if is_today else 12,
        "now_time_label": now_local.strftime("%H:%M") if is_today else "",
        "prefs": {
            "swell_dir_min": prefs.best_swell_direction_min,
            "swell_dir_max": prefs.best_swell_direction_max,
            "swell_size_min": _pref("swell_size", prefs.best_swell_size_min),
            "swell_size_max": _pref("swell_size", prefs.best_swell_size_max),
            "swell_period_min": prefs.best_swell_wave_period_min,
            "swell_period_max": prefs.best_swell_wave_period_max,
            "wind_dir_min": prefs.best_wind_direction_min,
            "wind_dir_max": prefs.best_wind_direction_max,
            "wind_speed_min": _pref("wind_speed", prefs.best_wind_speed_min),
            "wind_speed_max": _pref("wind_speed", prefs.best_wind_speed_max),
        },
        "sunrise_hour": (sr_local.hour + sr_local.minute / 60 if sr_local else 6),
        "sunset_hour": (ss_local.hour + ss_local.minute / 60 if ss_local else 20),
        "sunrise_label": sr_local.strftime("%H:%M") if sr_local else "",
        "sunset_label": ss_local.strftime("%H:%M") if ss_local else "",
    }
    return result


@login_required
def spot_detail(request, spot_id):
    """Display surf spot details with weather data."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    # Permission check: user owns spot or spot is public
    if spot.created_by != request.user and spot.visibility != "public":
        messages.error(request, "You do not have permission to view this spot.")
        return redirect("surf:spot_list")

    spot_tz = get_spot_timezone(spot)
    now_local = timezone.now().astimezone(spot_tz)
    today = now_local.date()

    # Fetch only today's forecast (24h) for initial render
    day_start_local = datetime(today.year, today.month, today.day, tzinfo=spot_tz)
    day_start_utc = day_start_local.astimezone(ZoneInfo("UTC"))

    spot_details = {}
    today_forecast = weather_service_manager.get_forecast_from_db(
        spot,
        forecast_start=day_start_utc,
        hours=24,
        start_midnight=False,
        units=request.user.preferred_units,
    )

    # Check staleness — trigger 7-day background fetch if needed
    data_age_limit = timezone.now() - timedelta(hours=2)
    is_stale = (
        not spot.last_forecast_update or spot.last_forecast_update < data_age_limit
    )
    if not today_forecast or len(today_forecast) < 24 or is_stale:
        messages.warning(
            request,
            "Weather forecast data is incomplete or missing. "
            "A background task has been triggered to fetch the latest forecast. "
            "Please check back later.",
        )
        fetch_forecast_for_spot.delay(spot.id, hours=168)

    spot_details["nowcast"] = today_forecast

    # Lazy-create user preferences for this spot (needed for forecast viz best ranges)
    prefs, _created = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )

    # Serialize today's forecast for the interactive viz component
    forecast_json = _serialize_day_forecast_json(
        today_forecast,
        prefs,
        spot,
        spot_tz,
        request.user.preferred_units,
        today,
    )

    # Generate day pills for the 7-day selector
    forecast_days = []
    for i in range(7):
        d = today + timedelta(days=i)
        if i == 0:
            label = "Today"
        else:
            label = d.strftime("%a %-d")
        forecast_days.append({"iso": d.isoformat(), "label": label, "is_today": i == 0})

    context = {
        "spot": spot,
        "spot_details": spot_details,
        "spot_tz": spot_tz,
        "prefs": prefs,
        "forecast_json": json.dumps(forecast_json),
        "forecast_days": forecast_days,
        "today_iso": today.isoformat(),
        "user": request.user,
        "nav_active": "spots",
    }
    return render(request, "surf/spot_detail.html", context)


@login_required
def spot_forecast_day(request, spot_id, day_date):
    """HTMX endpoint: return forecast visualization partial for a specific day."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if spot.created_by != request.user and spot.visibility != "public":
        return render(
            request,
            "surf/includes/forecast_day_partial.html",
            {
                "forecast_json": "{}",
                "has_data": False,
            },
        )

    target_date = datetime.strptime(day_date, "%Y-%m-%d").date()
    spot_tz = get_spot_timezone(spot)

    # Fetch 24h of weather data for the target day
    day_start_local = datetime(
        target_date.year,
        target_date.month,
        target_date.day,
        tzinfo=spot_tz,
    )
    day_start_utc = day_start_local.astimezone(ZoneInfo("UTC"))

    forecast = weather_service_manager.get_forecast_from_db(
        spot,
        forecast_start=day_start_utc,
        hours=24,
        start_midnight=False,
        units=request.user.preferred_units,
    )

    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )

    forecast_json = _serialize_day_forecast_json(
        forecast, prefs, spot, spot_tz, request.user.preferred_units, target_date
    )

    return render(
        request,
        "surf/includes/forecast_day_partial.html",
        {
            "forecast_json": json.dumps(forecast_json),
            "has_data": bool(forecast),
        },
    )


@login_required
def spot_tab_insights(request, spot_id):
    """HTMX endpoint: return Insights tab content for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return HttpResponse("")

    spot_tz = get_spot_timezone(spot)
    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )
    session_stats = spot.session_stats_set.filter(user=request.user).first()
    chart_data = get_session_condition_chart_data(spot, request.user, prefs=prefs)
    session_count = spot.sessions.filter(user=request.user).count()

    return render(
        request,
        "surf/includes/insights_tab_partial.html",
        {
            "spot": spot,
            "spot_tz": spot_tz,
            "prefs": prefs,
            "session_stats": session_stats,
            "session_count": session_count,
            "chart_data": chart_data,
        },
    )


@login_required
def spot_tab_log(request, spot_id):
    """HTMX endpoint: return Log tab content for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return HttpResponse("")

    return render(
        request,
        "surf/includes/log_tab_partial.html",
        {"spot": spot},
    )


@login_required
def spot_log_sessions(request, spot_id):
    """HTMX endpoint: paginated sessions for a spot's log tab."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return HttpResponse("")

    spot_tz = get_spot_timezone(spot)
    sessions = spot.sessions.filter(user=request.user).order_by("-datetime")

    paginator = Paginator(sessions, 5)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    return render(
        request,
        "surf/includes/log_session_rows.html",
        {
            "spot": spot,
            "spot_tz": spot_tz,
            "sessions": page_obj,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        },
    )


@login_required
def spot_log_checks(request, spot_id):
    """HTMX endpoint: paginated spot checks for a spot's log tab."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return HttpResponse("")

    spot_tz = get_spot_timezone(spot)
    checks = spot.checks.filter(user=request.user).order_by("-datetime")

    paginator = Paginator(checks, 5)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    return render(
        request,
        "surf/includes/log_check_rows.html",
        {
            "spot": spot,
            "spot_tz": spot_tz,
            "checks": page_obj,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        },
    )


@login_required
def session_list(request):
    """Display user's surf sessions with filtering and sorting."""
    sessions = SurfSession.objects.filter(user=request.user).select_related("surfspot")

    # Get filter parameters
    name_filter = request.GET.get("name", "")
    surf_spot_filter = request.GET.get("surf_spot", "")
    favorite_filter = request.GET.get("favorite", "")
    sort_by = request.GET.get("sort", "-datetime")  # Default to newest first

    # Apply filters
    if name_filter:
        sessions = sessions.filter(surfspot__name__icontains=name_filter)

    if surf_spot_filter:
        sessions = sessions.filter(surfspot__name__icontains=surf_spot_filter)

    if favorite_filter == "true":
        sessions = sessions.filter(favorite=True)
    elif favorite_filter == "false":
        sessions = sessions.filter(favorite=False)

    # Apply sorting
    valid_sort_fields = [
        "datetime",
        "-datetime",
        "surfspot__name",
        "-surfspot__name",
        "favorite",
        "-favorite",
        "personal_rating",
        "-personal_rating",
        "surf_condition_rating",
        "-surf_condition_rating",
    ]

    if sort_by in valid_sort_fields:
        sessions = sessions.order_by(sort_by)
    else:
        sessions = sessions.order_by("-datetime")

    # Get all surf spots for filter dropdown
    user_surf_spots = (
        SurfSpot.objects.filter(sessions__user=request.user).distinct().order_by("name")
    )

    is_filtered = bool(name_filter or surf_spot_filter or favorite_filter)
    filtered_count = sessions.count()
    total_sessions = (
        SurfSession.objects.filter(user=request.user).count()
        if is_filtered
        else filtered_count
    )

    # Paginate sessions
    paginator = Paginator(sessions, 20)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    # Build query string without page param for load-more URLs
    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()

    # HTMX pagination: return rows partial only
    if request.headers.get("HX-Request"):
        return render(
            request,
            "surf/includes/session_list_rows.html",
            {
                "sessions": page_obj,
                "has_next": page_obj.has_next(),
                "next_page": page_obj.next_page_number()
                if page_obj.has_next()
                else None,
                "query_string": query_string,
            },
        )

    # Spot check count for conditional section header
    check_qs = SurfSpotCheck.objects.filter(user=request.user)
    if surf_spot_filter:
        check_qs = check_qs.filter(surfspot__name__icontains=surf_spot_filter)
    check_count = check_qs.count()

    context = {
        "sessions": page_obj,
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "query_string": query_string,
        "check_count": check_count,
        "filtered_count": filtered_count,
        "total_sessions": total_sessions,
        "user_surf_spots": user_surf_spots,
        "current_filters": {
            "name": name_filter,
            "surf_spot": surf_spot_filter,
            "favorite": favorite_filter,
            "sort": sort_by,
        },
        "nav_active": "logbook",
    }
    return render(request, "surf/session_list.html", context)


@login_required
def check_list(request):
    """HTMX endpoint: paginated spot checks for the session list page."""
    checks = SurfSpotCheck.objects.filter(user=request.user).select_related("surfspot")
    surf_spot_filter = request.GET.get("surf_spot", "")
    if surf_spot_filter:
        checks = checks.filter(surfspot__name__icontains=surf_spot_filter)
    checks = checks.order_by("-datetime")

    paginator = Paginator(checks, 20)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()

    return render(
        request,
        "surf/includes/check_list_rows.html",
        {
            "checks": page_obj,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
            "query_string": query_string,
        },
    )


@login_required
def session_detail(request, session_id):
    """Display surf session details."""
    session = get_object_or_404(
        SurfSession.objects.select_related("surfspot"), id=session_id, user=request.user
    )

    # Get hourly weather conditions around the session time
    duration_hours = 2
    if hasattr(session, "elapsed_time") and session.elapsed_time:
        time_parts = str(session.elapsed_time).split(":")
        duration_hours = int(time_parts[0]) + int(time_parts[1]) / 60

    session_weather, hourly_weather = _get_hourly_weather(
        session.surfspot, session.datetime, duration_hours
    )

    spot_tz = get_spot_timezone(session.surfspot)

    context = {
        "session": session,
        "session_weather": session_weather,
        "hourly_weather": hourly_weather,
        "spot_tz": spot_tz,
        "nav_active": "logbook",
    }
    return render(request, "surf/session_detail.html", context)


@login_required
def spot_csv_upload(request, spot_id):
    """Handle CSV file upload for a specific spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    # Permission: user owns spot or spot is public
    if spot.created_by != request.user and spot.visibility != "public":
        messages.error(request, "You do not have permission to upload to this spot.")
        return redirect("surf:spot_list")

    if request.method == "POST":
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = form.cleaned_data["csv_file"]
            update_mode = form.cleaned_data.get("update_existing_sessions", False)

            # Read file content
            csv_content = csv_file.read().decode("utf-8")

            # Process the CSV with the specific spot
            results = process_garmin_csv_upload_for_spot(
                request.user, csv_content, spot, update_mode=update_mode
            )

            if results["success"]:
                sessions_created = results["sessions_created"]
                sessions_updated = results.get("sessions_updated", 0)
                sessions_skipped = results.get("sessions_skipped", 0)

                # Build success message
                parts = []
                if sessions_created > 0:
                    parts.append(f"Created {sessions_created} new session(s)")
                if sessions_updated > 0:
                    parts.append(f"Updated {sessions_updated} session(s)")
                if sessions_skipped > 0:
                    skip_msg = (
                        "identical session(s)"
                        if update_mode
                        else "duplicate session(s)"
                    )
                    parts.append(f"Skipped {sessions_skipped} {skip_msg}")

                success_msg = f"Import complete for {spot.name}: {', '.join(parts) if parts else 'No changes'}."
                messages.success(request, success_msg)

                # Show warnings even on successful uploads (e.g., duplicate info)
                for warning in results.get("warnings", []):
                    messages.warning(request, warning)

                return redirect("surf:spot_detail", spot_id=spot.id)
            else:
                # Show errors
                for error in results["errors"]:
                    messages.error(request, error)

                # Show warnings
                for warning in results["warnings"]:
                    messages.warning(request, warning)
    else:
        form = CSVUploadForm()

    context = {
        "form": form,
        "spot": spot,
        "title": f"Upload Sessions for {spot.name}",
        "nav_active": "spots",
    }
    return render(request, "surf/spot_csv_upload.html", context)


@login_required
def session_create(request, spot_id):
    """Create a new surf session for a specific spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    # Permission: user owns spot or spot is public
    if spot.created_by != request.user and spot.visibility != "public":
        messages.error(request, "You do not have permission to add sessions here.")
        return redirect("surf:spot_list")

    if request.method == "POST":
        form = SurfSessionForm(request.POST)
        if form.is_valid():
            session = form.save(commit=False)
            session.surfspot = spot
            session.user = request.user
            # User enters local time — convert to true UTC for storage
            spot_tz = get_spot_timezone(spot)
            naive_dt = session.datetime.replace(tzinfo=None)
            from zoneinfo import ZoneInfo

            session.datetime = naive_dt.replace(tzinfo=spot_tz).astimezone(
                ZoneInfo("UTC")
            )
            session.save()
            messages.success(request, f"Session added to {spot.name} successfully.")
            return redirect("surf:spot_detail", spot_id=spot.id)
    else:
        form = SurfSessionForm()

    context = {
        "form": form,
        "spot": spot,
        "title": f"Add Session to {spot.name}",
        "nav_active": "spots",
    }
    return render(request, "surf/session_create.html", context)


@login_required
def session_edit(request, session_id):
    """Edit surf session details."""
    session = get_object_or_404(
        SurfSession.objects.select_related("surfspot"), id=session_id, user=request.user
    )

    spot_tz = get_spot_timezone(session.surfspot)

    if request.method == "POST":
        form = SurfSessionForm(request.POST, instance=session)
        if form.is_valid():
            obj = form.save(commit=False)
            # User enters local time — convert to true UTC for storage
            naive_dt = obj.datetime.replace(tzinfo=None)
            from zoneinfo import ZoneInfo

            obj.datetime = naive_dt.replace(tzinfo=spot_tz).astimezone(ZoneInfo("UTC"))
            obj.save()
            messages.success(request, "Session updated successfully.")
            return redirect("surf:session_detail", session_id=session.id)
    else:
        form = SurfSessionForm(instance=session)
        # Convert stored UTC to spot-local for form display
        local_dt = session.datetime.astimezone(spot_tz)
        form.initial["datetime"] = local_dt.strftime("%Y-%m-%dT%H:%M")

    context = {
        "form": form,
        "session": session,
        "title": f"Edit {session.title or session.surfspot.name}",
        "nav_active": "logbook",
    }
    return render(request, "surf/session_edit.html", context)


@login_required
@require_http_methods(["POST"])
def session_delete(request, session_id):
    """Delete surf session."""
    session = get_object_or_404(SurfSession, id=session_id, user=request.user)

    session_title = session.title or session.surfspot.name
    session.delete()

    messages.success(request, f"Session '{session_title}' deleted successfully.")
    return redirect("surf:session_list")


@login_required
@require_http_methods(["POST"])
def session_bulk_delete(request):
    """Delete multiple surf sessions."""
    session_ids = request.POST.getlist("session_ids")

    if not session_ids:
        messages.error(request, "No sessions selected for deletion.")
        return redirect("surf:session_list")

    # Get sessions owned by the user
    sessions = SurfSession.objects.filter(id__in=session_ids, user=request.user)

    session_count = sessions.count()
    sessions.delete()

    messages.success(
        request,
        f"{session_count} session{'s' if session_count != 1 else ''} deleted successfully.",
    )
    return redirect("surf:session_list")


@login_required
def spot_create(request):
    """Create a new surf spot."""
    if request.method == "POST":
        form = SurfSpotCreateForm(request.POST)
        if form.is_valid():
            spot = form.save(commit=False)
            spot.created_by = request.user
            spot.save()

            # Trigger background task to fetch forecast data
            fetch_forecast_for_spot.delay(spot.id)
            messages.success(
                request,
                f"Successfully created surf spot '{spot.name}'. Weather forecast is being fetched in the background.",
            )

            return redirect("surf:spot_detail", spot_id=spot.id)
    else:
        form = SurfSpotCreateForm()

    context = {
        "form": form,
        "title": "Add New Surf Spot",
        "user": request.user,
        "nav_active": "spots",
    }
    return render(request, "surf/spot_create.html", context)


@login_required
@require_http_methods(["POST"])
def spot_delete(request, spot_id):
    """Delete surf spot and all related weather data."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not _can_edit_spot(request.user, spot):
        messages.error(request, "You do not have permission to delete this spot.")
        return redirect("surf:spot_detail", spot_id=spot.id)

    spot_name = spot.name
    spot.delete()  # This will cascade and delete all related WeatherData

    messages.success(request, f"Surf spot '{spot_name}' deleted successfully.")
    return redirect("surf:spot_list")


@login_required
def spot_edit(request, spot_id):
    """Edit surf spot details."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not _can_edit_spot(request.user, spot):
        messages.error(request, "You do not have permission to edit this spot.")
        return redirect("surf:spot_detail", spot_id=spot.id)

    if request.method == "POST":
        form = SurfSpotEditForm(request.POST, instance=spot)
        if form.is_valid():
            form.save()
            messages.success(request, f"Surf spot '{spot.name}' updated successfully.")
            return redirect("surf:spot_detail", spot_id=spot.id)
    else:
        form = SurfSpotEditForm(instance=spot)

    context = {
        "form": form,
        "spot": spot,
        "title": f"Edit {spot.name}",
        "is_edit": True,
        "nav_active": "spots",
    }
    return render(request, "surf/spot_edit.html", context)


@login_required
def spot_preferences_edit(request, spot_id):
    """Edit user's condition preferences for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    # Permission: user owns spot or spot is public
    if spot.created_by != request.user and spot.visibility != "public":
        messages.error(
            request, "You do not have permission to edit preferences for this spot."
        )
        return redirect("surf:spot_list")

    prefs, _created = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )

    if request.method == "POST":
        form = UserSurfSpotPreferencesForm(request.POST, instance=prefs)
        if form.is_valid():
            form.save()
            messages.success(request, "Preferences updated successfully.")
            return redirect("surf:spot_detail", spot_id=spot.id)
    else:
        form = UserSurfSpotPreferencesForm(instance=prefs)

    context = {
        "form": form,
        "spot": spot,
        "prefs": prefs,
        "title": f"Preferences for {spot.name}",
        "nav_active": "spots",
    }
    return render(request, "surf/spot_preferences_edit.html", context)


@login_required
def spot_preferences_partial(request, spot_id):
    """HTMX partial: display or edit preferences inline on spot_detail."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return render(request, "surf/includes/spot_preferences_partial.html", {})

    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )
    session_count = spot.sessions.filter(user=request.user).count()
    edit_mode = request.GET.get("edit") == "1"

    return render(
        request,
        "surf/includes/spot_preferences_partial.html",
        {
            "spot": spot,
            "prefs": prefs,
            "session_count": session_count,
            "edit_mode": edit_mode,
        },
    )


@login_required
@require_http_methods(["POST"])
def spot_favorite_toggle(request, spot_id):
    """HTMX endpoint: toggle favorite status for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )
    prefs.is_favorite = not prefs.is_favorite
    prefs.save(update_fields=["is_favorite"])
    return render(
        request,
        "surf/includes/spot_favorite_star.html",
        {"spot": spot, "is_favorite": prefs.is_favorite},
    )


@login_required
@require_http_methods(["POST"])
def spot_notes_save(request, spot_id):
    """HTMX endpoint: save user notes for a spot and return display partial."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )
    prefs.notes = request.POST.get("notes", "").strip()
    prefs.save(update_fields=["notes"])
    return render(
        request,
        "surf/includes/spot_notes_partial.html",
        {"spot": spot, "prefs": prefs},
    )


@login_required
@require_http_methods(["POST"])
def spot_preferences_save(request, spot_id):
    """HTMX endpoint: save preferences and return display partial."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return render(request, "surf/includes/spot_preferences_partial.html", {})

    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )

    # Update all preference fields from POST data
    float_fields = [
        "best_swell_direction_min",
        "best_swell_direction_max",
        "best_swell_size_min",
        "best_swell_size_max",
        "best_swell_wave_period_min",
        "best_swell_wave_period_max",
        "best_wind_direction_min",
        "best_wind_direction_max",
        "best_wind_speed_min",
        "best_wind_speed_max",
    ]
    for field in float_fields:
        value = request.POST.get(field)
        if value:
            setattr(prefs, field, float(value))
        else:
            setattr(prefs, field, None)

    prefs.best_tide = request.POST.get("best_tide", "") or ""
    prefs.save()

    session_count = spot.sessions.filter(user=request.user).count()
    return render(
        request,
        "surf/includes/spot_preferences_partial.html",
        {
            "spot": spot,
            "prefs": prefs,
            "session_count": session_count,
            "edit_mode": False,
        },
    )


@login_required
def spot_preferences_suggest(request, spot_id):
    """HTMX endpoint: derive preferences from session history and return edit partial with suggested values."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return render(request, "surf/includes/spot_preferences_partial.html", {})

    prefs, _ = UserSurfSpotPreferences.objects.get_or_create(
        user=request.user, spot=spot
    )

    suggestions = derive_spot_preferences(spot, request.user)
    if suggestions:
        # Apply suggestions to prefs object (in-memory, not saved yet)
        for field, value in suggestions.items():
            setattr(prefs, field, value)

    session_count = spot.sessions.filter(user=request.user).count()
    return render(
        request,
        "surf/includes/spot_preferences_partial.html",
        {
            "spot": spot,
            "prefs": prefs,
            "session_count": session_count,
            "edit_mode": True,
        },
    )


@login_required
def check_create(request, spot_id):
    """Create a quick spot check observation."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if spot.created_by != request.user and spot.visibility != "public":
        messages.error(request, "You do not have permission to check this spot.")
        return redirect("surf:spot_list")

    spot_tz = get_spot_timezone(spot)

    if request.method == "POST":
        form = SurfSpotCheckForm(request.POST)
        if form.is_valid():
            check = form.save(commit=False)
            check.surfspot = spot
            check.user = request.user
            # User enters local time — convert to UTC
            from zoneinfo import ZoneInfo

            naive_dt = check.datetime.replace(tzinfo=None)
            check.datetime = naive_dt.replace(tzinfo=spot_tz).astimezone(
                ZoneInfo("UTC")
            )
            check.save()
            messages.success(request, f"Spot check at {spot.name} saved.")
            return redirect("surf:check_detail", check_id=check.id)
    else:
        # Pre-fill datetime with now in spot-local timezone
        local_now = timezone.now().astimezone(spot_tz)
        form = SurfSpotCheckForm(
            initial={"datetime": local_now.strftime("%Y-%m-%dT%H:%M")}
        )

    context = {
        "form": form,
        "spot": spot,
        "spot_tz": spot_tz,
        "nav_active": "spots",
    }
    return render(request, "surf/check_create.html", context)


@login_required
def check_detail(request, check_id):
    """Display spot check details with weather context."""
    check = get_object_or_404(
        SurfSpotCheck.objects.select_related("surfspot"),
        id=check_id,
        user=request.user,
    )

    session_weather, hourly_weather = _get_hourly_weather(
        check.surfspot, check.datetime, duration_hours=0
    )

    spot_tz = get_spot_timezone(check.surfspot)

    context = {
        "check": check,
        "session_weather": session_weather,
        "hourly_weather": hourly_weather,
        "spot_tz": spot_tz,
        "nav_active": "spots",
    }
    return render(request, "surf/check_detail.html", context)


@login_required
def check_edit(request, check_id):
    """Edit a spot check."""
    check = get_object_or_404(
        SurfSpotCheck.objects.select_related("surfspot"),
        id=check_id,
        user=request.user,
    )
    spot_tz = get_spot_timezone(check.surfspot)

    if request.method == "POST":
        form = SurfSpotCheckForm(request.POST, instance=check)
        if form.is_valid():
            obj = form.save(commit=False)
            from zoneinfo import ZoneInfo

            naive_dt = obj.datetime.replace(tzinfo=None)
            obj.datetime = naive_dt.replace(tzinfo=spot_tz).astimezone(ZoneInfo("UTC"))
            obj.save()
            messages.success(request, "Spot check updated.")
            return redirect("surf:check_detail", check_id=check.id)
    else:
        form = SurfSpotCheckForm(instance=check)
        local_dt = check.datetime.astimezone(spot_tz)
        form.initial["datetime"] = local_dt.strftime("%Y-%m-%dT%H:%M")

    context = {
        "form": form,
        "check": check,
        "spot": check.surfspot,
        "spot_tz": spot_tz,
        "nav_active": "spots",
    }
    return render(request, "surf/check_edit.html", context)


@login_required
@require_http_methods(["POST"])
def check_delete(request, check_id):
    """Delete a spot check."""
    check = get_object_or_404(SurfSpotCheck, id=check_id, user=request.user)
    spot_id = check.surfspot_id
    check.delete()
    messages.success(request, "Spot check deleted.")

    referer = request.META.get("HTTP_REFERER")
    if referer:
        return redirect(referer)
    return redirect("surf:spot_detail", spot_id=spot_id)


@login_required
def convert_check_to_session(request, check_id):
    """Convert a spot check into a full surf session."""
    check = get_object_or_404(
        SurfSpotCheck.objects.select_related("surfspot"),
        id=check_id,
        user=request.user,
    )
    spot = check.surfspot
    spot_tz = get_spot_timezone(spot)

    if request.method == "POST":
        form = SurfSessionForm(request.POST)
        if form.is_valid():
            session = form.save(commit=False)
            session.surfspot = spot
            session.user = request.user
            from zoneinfo import ZoneInfo

            naive_dt = session.datetime.replace(tzinfo=None)
            session.datetime = naive_dt.replace(tzinfo=spot_tz).astimezone(
                ZoneInfo("UTC")
            )
            session.save()
            check.delete()
            messages.success(
                request, f"Spot check converted to session at {spot.name}."
            )
            return redirect("surf:session_detail", session_id=session.id)
    else:
        # Pre-fill form with check data in spot-local timezone
        local_dt = check.datetime.astimezone(spot_tz)
        form = SurfSessionForm(
            initial={
                "datetime": local_dt.strftime("%Y-%m-%dT%H:%M"),
                "wave_size": check.wave_size,
                "surf_condition_rating": check.surf_condition_rating,
                "crowd_rating": check.crowd_rating,
                "comment": check.comment,
            }
        )

    context = {
        "form": form,
        "spot": spot,
        "check": check,
        "spot_tz": spot_tz,
        "title": f"Convert Check to Session at {spot.name}",
        "is_conversion": True,
        "nav_active": "spots",
    }
    return render(request, "surf/session_create.html", context)


def imprint(request):
    """Display imprint page."""
    return render(request, "imprint.html")


def privacy(request):
    """Display privacy policy page."""
    return render(request, "privacy.html")


def about(request):
    """Display about page."""
    return render(request, "about.html")


@login_required
def plan(request):
    """Surf planning placeholder page."""
    return render(request, "surf/plan.html", {"nav_active": "plan"})
