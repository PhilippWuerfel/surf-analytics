from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import CSVUploadForm, SessionEditForm, SurfSpotCreateForm
from .models import SurfSession, SurfSpot
from .services import recommendation_service
from .utils import process_garmin_csv_upload, process_garmin_csv_upload_for_spot

User = get_user_model()


@login_required
def home(request):
    """Home dashboard with daily top 5 surf spots."""
    # Get top recommended spots for the user
    top_spots = recommendation_service.get_top_spots_for_user(request.user, limit=5)

    context = {
        "top_spots": top_spots,
        "user": request.user,
    }
    return render(request, "surf/home.html", context)


@login_required
def spot_list(request):
    """Display surf spots with persona-adaptive UI and live surf conditions."""
    # Get all spots with optimized session count queries
    # Prefetch user sessions to avoid N+1 queries when counting sessions per spot
    spots = SurfSpot.objects.prefetch_related(
        "sessions"  # Pre-fetch all sessions for all spots
    ).order_by("name")

    # Build enriched spot data with surf conditions and forecast summaries
    # This view serves the main spots listing with real-time condition indicators
    spots_with_conditions = []
    for spot in spots:
        try:
            # Fetch nowcast data (current surf conditions) from database cache
            # Uses 1-hour cache timeout for balance of freshness vs performance
            current_conditions = (
                recommendation_service.weather_service.get_cached_nowcast(
                    spot, max_age_hours=1
                )
            )

            # Fetch 3-day forecast data from database cache
            # Provides short-term forecast for user planning decisions
            forecast = recommendation_service.weather_service.get_cached_forecast(
                spot, hours=72, max_age_hours=1
            )

            # Calculate surf condition score from nowcast data
            # Score represents surf quality on 0-10 scale, considering waves/wind/conditions
            if current_conditions:
                base_score = (
                    recommendation_service.weather_service.calculate_spot_score(
                        current_conditions
                    )
                )
                # Apply user-specific preferences (experience level, preferred conditions)
                user_score = recommendation_service._apply_user_preferences(
                    spot, request.user, base_score
                )
                # Format conditions for display based on user's persona (basic vs advanced)
                formatted_conditions = (
                    recommendation_service._format_conditions_for_user(
                        current_conditions, request.user
                    )
                )
            else:
                # No surf condition data available - be honest about missing data
                base_score = None
                user_score = None
                formatted_conditions = None

            # Process hourly forecast into daily summaries for easier consumption
            # Groups 72 hours of data into 3 daily previews with averaged conditions
            forecast_days = []
            if forecast:
                # Group hourly forecast by day (next 3 days)
                daily_forecast = {}
                for hour_conditions in forecast:
                    date = hour_conditions["datetime"].date()
                    if date not in daily_forecast:
                        daily_forecast[date] = []
                    daily_forecast[date].append(hour_conditions)

                # Calculate daily averages and scores for next 3 days
                # Each day gets a single representative score for quick assessment
                for date in sorted(daily_forecast.keys())[:3]:
                    day_hours = daily_forecast[date]
                    if day_hours:  # Ensure we have data for this day
                        # Average all hourly conditions into single daily values
                        avg_conditions = (
                            recommendation_service._calculate_daily_average(day_hours)
                        )
                        # Calculate score for averaged daily conditions
                        day_score = (
                            recommendation_service.weather_service.calculate_spot_score(
                                avg_conditions
                            )
                        )
                        # Apply user preferences to daily score
                        day_user_score = recommendation_service._apply_user_preferences(
                            spot, request.user, day_score
                        )

                        forecast_days.append(
                            {
                                "date": date,
                                "score": day_user_score,
                                "indicator": recommendation_service._get_condition_indicator(
                                    day_user_score
                                ),
                                "conditions": recommendation_service._format_conditions_for_user(
                                    avg_conditions, request.user
                                ),
                            }
                        )

            # Build final spot data structure for template rendering
            spots_with_conditions.append(
                {
                    "spot": spot,
                    "conditions": formatted_conditions,
                    "score": user_score,
                    "indicator": "❓"
                    if user_score is None
                    else recommendation_service._get_condition_indicator(user_score),
                    "forecast_days": forecast_days,
                    # Efficiently count user sessions using prefetched data
                    "user_sessions_count": len(
                        [s for s in spot.sessions.all() if s.user_id == request.user.id]
                    ),
                    "has_conditions": current_conditions is not None,
                }
            )
        except Exception:
            # Graceful degradation when surf condition data is unavailable
            # Be honest about data retrieval failures
            spots_with_conditions.append(
                {
                    "spot": spot,
                    "conditions": None,
                    "score": None,
                    "indicator": "⚠️",  # Warning indicator for data retrieval errors
                    "forecast_days": [],
                    # Efficiently count user sessions using prefetched data
                    "user_sessions_count": len(
                        [s for s in spot.sessions.all() if s.user_id == request.user.id]
                    ),
                    "has_conditions": False,
                    "error": True,
                }
            )

    # Sort spots by surf condition score - best conditions appear first
    # Spots without data (None scores) appear at the end
    spots_with_conditions.sort(key=lambda x: (x["score"] is None, -(x["score"] or 0)))

    context = {
        "spots_with_conditions": spots_with_conditions,
        "total_spots": len(spots_with_conditions),
        "user": request.user,
    }
    return render(request, "surf/spot_list.html", context)


@login_required
def spot_map(request):
    """Display interactive map of all surf spots with nowcast condition indicators."""
    # Get all spots for map display with optimized session count queries
    spots = SurfSpot.objects.prefetch_related(
        "sessions"  # Pre-fetch all sessions for all spots
    ).all()

    # Prepare spot data with nowcast conditions for map markers
    # Map view focuses on current conditions only (no forecast summaries needed)
    spots_with_conditions = []
    for spot in spots:
        try:
            # Fetch nowcast data (current surf conditions) for map marker display
            # Map markers show real-time condition indicators for quick assessment
            current_conditions = (
                recommendation_service.weather_service.get_cached_nowcast(spot)
            )

            # Calculate surf condition score for map marker color/indicator
            if current_conditions:
                base_score = (
                    recommendation_service.weather_service.calculate_spot_score(
                        current_conditions
                    )
                )
            else:
                base_score = None  # No score when surf condition data unavailable

            # Apply user preferences to personalize map display
            user_score = recommendation_service._apply_user_preferences(
                spot, request.user, base_score
            )

            # Build spot data for map rendering with condition indicators
            spots_with_conditions.append(
                {
                    "spot": spot,
                    "score": user_score,
                    "indicator": "❓"
                    if user_score is None
                    else recommendation_service._get_condition_indicator(user_score),
                    # Efficiently count user sessions using prefetched data
                    "user_sessions_count": len(
                        [s for s in spot.sessions.all() if s.user_id == request.user.id]
                    ),
                    "conditions": recommendation_service._format_conditions_for_user(
                        current_conditions, request.user
                    ),
                    "has_conditions": current_conditions is not None,
                }
            )
        except Exception:
            # Graceful degradation when surf condition data is unavailable
            # Be honest about data retrieval failures on map
            spots_with_conditions.append(
                {
                    "spot": spot,
                    "score": None,
                    "indicator": "⚠️",  # Warning indicator for data retrieval errors
                    # Efficiently count user sessions using prefetched data
                    "user_sessions_count": len(
                        [s for s in spot.sessions.all() if s.user_id == request.user.id]
                    ),
                    "conditions": None,
                    "has_conditions": False,
                    "error": True,
                }
            )

    context = {
        "spots_with_conditions": spots_with_conditions,
        "user": request.user,
    }
    return render(request, "surf/spot_map.html", context)


@login_required
def spot_detail(request, spot_id):
    """Display surf spot details with weather data."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    # Get detailed spot information with conditions and forecast
    spot_details = recommendation_service.get_spot_details(spot, request.user)

    context = {
        "spot": spot,
        "spot_details": spot_details,
        "user": request.user,
    }
    return render(request, "surf/spot_detail.html", context)


@login_required
def session_list(request):
    """Display user's surf sessions with filtering and sorting."""
    sessions = SurfSession.objects.filter(user=request.user)

    # Get filter parameters
    surf_spot_filter = request.GET.get("surf_spot", "")
    title_filter = request.GET.get("title", "")
    favorite_filter = request.GET.get("favorite", "")
    sort_by = request.GET.get("sort", "-datetime")  # Default to newest first

    # Apply filters
    if surf_spot_filter:
        sessions = sessions.filter(surfspot__name__icontains=surf_spot_filter)

    if title_filter:
        sessions = sessions.filter(title__icontains=title_filter)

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
        "title",
        "-title",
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

    context = {
        "sessions": sessions,
        "total_sessions": sessions.count(),
        "user_surf_spots": user_surf_spots,
        "current_filters": {
            "surf_spot": surf_spot_filter,
            "title": title_filter,
            "favorite": favorite_filter,
            "sort": sort_by,
        },
    }
    return render(request, "surf/session_list.html", context)


@login_required
def session_detail(request, session_id):
    """Display surf session details."""
    session = get_object_or_404(SurfSession, id=session_id, user=request.user)

    # Get hourly weather conditions around the session time
    session_weather = None
    hourly_weather = []
    if session.surfspot.latitude and session.surfspot.longitude:
        try:
            from datetime import timedelta

            from weather.models import WeatherData

            # Get session duration but limit total hours to prevent endless displays
            if hasattr(session, "session_time") and session.session_time:
                # Parse session time (format like "2:30:00" for 2 hours 30 minutes)
                time_parts = str(session.session_time).split(":")
                session_duration_hours = int(time_parts[0]) + int(time_parts[1]) / 60
            else:
                # Default session duration assumption
                session_duration_hours = 2

            # Get hourly data: 1 hour before + session duration + 1 hour after
            # But limit total to 5 hours maximum (1 before + 3 session + 1 after)
            total_hours = 1 + session_duration_hours + 1  # before + session + after
            if total_hours > 5:
                # Cap at 5 hours total: 1 before + 3 session + 1 after
                session_duration_hours = 3

            start_time = session.datetime - timedelta(hours=1)
            end_time = session.datetime + timedelta(hours=session_duration_hours + 1)

            weather_data_queryset = WeatherData.objects.filter(
                surfspot=session.surfspot, datetime__range=(start_time, end_time)
            ).order_by("datetime")

            # Convert to list of formatted weather data
            for weather_data in weather_data_queryset:
                weather_point = {
                    "datetime": weather_data.datetime,
                    "primary_swell": {
                        "height": weather_data.swell_wave_height or 0,
                        "direction": weather_data.swell_wave_direction or 0,
                        "period": weather_data.swell_wave_period or 0,
                    },
                    "secondary_swell": {
                        "height": weather_data.secondary_swell_wave_height or 0,
                        "direction": weather_data.secondary_swell_wave_direction or 0,
                        "period": weather_data.secondary_swell_wave_period or 0,
                    },
                    "wind": {
                        "speed": weather_data.wind_speed or 0,
                        "direction": weather_data.wind_direction or 0,
                    },
                    "sea_level": weather_data.sea_level_height_msl or 0,
                    "temperature": weather_data.air_temperature,
                    "is_session_time": (
                        session.datetime
                        <= weather_data.datetime
                        <= session.datetime + timedelta(hours=session_duration_hours)
                    ),
                }
                hourly_weather.append(weather_point)

            # Keep the single weather point for backward compatibility
            if hourly_weather:
                # Find weather data closest to session start time
                session_weather = min(
                    hourly_weather,
                    key=lambda x: abs(
                        (x["datetime"] - session.datetime).total_seconds()
                    ),
                )
        except Exception:
            pass

    context = {
        "session": session,
        "session_weather": session_weather,
        "hourly_weather": hourly_weather,
    }
    return render(request, "surf/session_detail.html", context)


@require_http_methods(["GET"])
def spot_weather_api(request, spot_id):
    """Provide weather data API endpoint for HTMX requests."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    weather_data = spot.weather_data.all()[:24]  # Last 24 hours

    return JsonResponse(
        {
            "weather_data": [
                {
                    "datetime": w.datetime.isoformat(),
                    "wave_height": w.wave_height,
                    "wind_speed": w.wind_speed,
                    "wind_direction": w.wind_direction,
                    "swell_height": w.swell_height,
                    "swell_direction": w.swell_direction,
                    "sea_level": w.sea_level,
                }
                for w in weather_data
            ]
        }
    )


@login_required
def csv_upload(request):
    """Handle CSV file upload for Garmin data."""
    if request.method == "POST":
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = form.cleaned_data["csv_file"]
            # Read file content
            csv_content = csv_file.read().decode("utf-8")

            # Process the CSV
            results = process_garmin_csv_upload(request.user, csv_content)

            if results["success"]:
                messages.success(
                    request,
                    f"Successfully imported {results['sessions_created']} session(s).",
                )
                return redirect("surf:session_list")
            else:
                # Show errors
                for error in results["errors"]:
                    messages.error(request, error)

                # Show warnings
                for warning in results["warnings"]:
                    messages.warning(request, warning)
    else:
        form = CSVUploadForm()

    context = {"form": form, "title": "Upload Garmin CSV Data"}
    return render(request, "surf/csv_upload.html", context)


@login_required
def spot_csv_upload(request, spot_id):
    """Handle CSV file upload for a specific spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if request.method == "POST":
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = form.cleaned_data["csv_file"]
            # Read file content
            csv_content = csv_file.read().decode("utf-8")

            # Process the CSV with the specific spot
            results = process_garmin_csv_upload_for_spot(
                request.user, csv_content, spot
            )

            if results["success"]:
                messages.success(
                    request,
                    f"Successfully imported {results['sessions_created']} session(s) "
                    f"for {spot.name}.",
                )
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

    context = {"form": form, "spot": spot, "title": f"Upload Sessions for {spot.name}"}
    return render(request, "surf/spot_csv_upload.html", context)


@login_required
def session_edit(request, session_id):
    """Edit surf session details."""
    session = get_object_or_404(SurfSession, id=session_id, user=request.user)

    if request.method == "POST":
        form = SessionEditForm(request.POST, instance=session)
        if form.is_valid():
            form.save()
            messages.success(request, "Session updated successfully.")
            return redirect("surf:session_detail", session_id=session.id)
    else:
        form = SessionEditForm(instance=session)

    context = {
        "form": form,
        "session": session,
        "title": f"Edit {session.title or session.surfspot.name}",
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
            if spot.latitude and spot.longitude:
                from weather.tasks import fetch_forecast_for_spot

                fetch_forecast_for_spot.delay(spot.id)
                messages.success(
                    request,
                    f"Successfully created surf spot '{spot.name}'. Weather forecast is being fetched in the background.",
                )
            else:
                messages.success(
                    request, f"Successfully created surf spot '{spot.name}'."
                )
                messages.info(request, "Add coordinates to get weather forecasts.")

            return redirect("surf:spot_detail", spot_id=spot.id)
    else:
        form = SurfSpotCreateForm()

    context = {
        "form": form,
        "title": "Add New Surf Spot",
        "user": request.user,
    }
    return render(request, "surf/spot_create.html", context)


@login_required
@require_http_methods(["POST"])
def spot_delete(request, spot_id):
    """Delete surf spot and all related weather data."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    spot_name = spot.name
    spot.delete()  # This will cascade and delete all related WeatherData

    messages.success(request, f"Surf spot '{spot_name}' deleted successfully.")
    return redirect("surf:spot_list")
