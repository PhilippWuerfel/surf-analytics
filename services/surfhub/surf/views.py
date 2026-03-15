from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_http_methods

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
from .services import (
    MIN_SESSIONS_FOR_SUGGEST,
    can_edit_spot,
    can_view_spot,
    derive_spot_preferences,
    get_filtered_sessions,
    get_filtered_spots,
    get_forecast_day_context,
    get_insights_tab_context,
    get_session_detail_context,
    get_spot_check_detail_context,
    get_spot_detail_forecast_context,
    localize_to_utc,
    process_garmin_csv_upload_for_spot,
)
from .utils import get_spot_timezone

User = get_user_model()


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

    # Recent activity: mixed sessions + spot checks
    recent_sessions = list(
        SurfSession.objects.filter(user=request.user)
        .select_related("surfspot")
        .order_by("-datetime")[:3]
    )
    recent_spot_checks = list(
        SurfSpotCheck.objects.filter(user=request.user)
        .select_related("surfspot")
        .order_by("-datetime")[:3]
    )
    recent_activity = sorted(
        [{"type": "session", "obj": s, "datetime": s.datetime} for s in recent_sessions]
        + [
            {"type": "spot_check", "obj": c, "datetime": c.datetime}
            for c in recent_spot_checks
        ],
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
    context = get_filtered_spots(request.user, request.GET)
    context["user"] = request.user
    context["nav_active"] = "spots"
    return render(request, "surf/spot_list.html", context)


@login_required
def spot_map(request):
    """Display interactive map of all surf spots with optional filtering."""
    context = get_filtered_spots(request.user, request.GET)
    context["user"] = request.user
    context["nav_active"] = "map"
    return render(request, "surf/spot_map.html", context)


@login_required
def spot_detail(request, spot_id):
    """Display surf spot details with weather data."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
        messages.error(request, "You do not have permission to view this spot.")
        return redirect("surf:spot_list")

    forecast_ctx = get_spot_detail_forecast_context(spot, request.user)

    if forecast_ctx["is_stale"]:
        messages.warning(
            request,
            "Weather forecast data is incomplete or missing. "
            "A background task has been triggered to fetch the latest forecast. "
            "Please check back later.",
        )

    context = {
        "spot": spot,
        "spot_tz": forecast_ctx["spot_tz"],
        "prefs": forecast_ctx["prefs"],
        "forecast_json": forecast_ctx["forecast_json"],
        "forecast_days": forecast_ctx["forecast_days"],
        "today_iso": forecast_ctx["today_iso"],
        "has_data": forecast_ctx["has_data"],
        "user": request.user,
        "nav_active": "spots",
    }
    return render(request, "surf/spot_detail.html", context)


@login_required
def spot_forecast_day(request, spot_id, day_date):
    """HTMX endpoint: return forecast visualization partial for a specific day."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
        return render(
            request,
            "surf/includes/forecast_day_partial.html",
            {
                "forecast_json": "{}",
                "has_data": False,
            },
        )

    context = get_forecast_day_context(spot, day_date, request.user)
    return render(request, "surf/includes/forecast_day_partial.html", context)


@login_required
def spot_tab_insights(request, spot_id):
    """HTMX endpoint: return Insights tab content for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return HttpResponse("")

    context = get_insights_tab_context(spot, request.user)
    return render(request, "surf/includes/insights_tab_partial.html", context)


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
def spot_log_spot_checks(request, spot_id):
    """HTMX endpoint: paginated spot checks for a spot's log tab."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if spot.created_by != request.user and spot.visibility != "public":
        return HttpResponse("")

    spot_tz = get_spot_timezone(spot)
    spot_checks = spot.checks.filter(user=request.user).order_by("-datetime")

    paginator = Paginator(spot_checks, 5)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    return render(
        request,
        "surf/includes/log_spot_check_rows.html",
        {
            "spot": spot,
            "spot_tz": spot_tz,
            "spot_checks": page_obj,
            "has_next": page_obj.has_next(),
            "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        },
    )


@login_required
def session_list(request):
    """Display user's surf sessions with filtering and sorting."""
    context = get_filtered_sessions(request.user, request.GET)

    # Paginate the filtered sessions queryset
    paginator = Paginator(context.pop("sessions"), 20)
    page_number = request.GET.get("page", 1)
    page_obj = paginator.get_page(page_number)

    # Build query string without page param for load-more URLs
    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()

    context["sessions"] = page_obj
    context["has_next"] = page_obj.has_next()
    context["next_page"] = page_obj.next_page_number() if page_obj.has_next() else None
    context["query_string"] = query_string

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

    context["nav_active"] = "logbook"
    return render(request, "surf/session_list.html", context)


@login_required
def spot_check_list(request):
    """HTMX endpoint: paginated spot checks for the session list page."""
    spot_checks = SurfSpotCheck.objects.filter(user=request.user).select_related(
        "surfspot"
    )
    surf_spot_filter = request.GET.get("surf_spot", "")
    if surf_spot_filter:
        spot_checks = spot_checks.filter(surfspot__name__icontains=surf_spot_filter)
    spot_checks = spot_checks.order_by("-datetime")

    paginator = Paginator(spot_checks, 20)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()

    return render(
        request,
        "surf/includes/spot_check_list_rows.html",
        {
            "spot_checks": page_obj,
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
    context = get_session_detail_context(session)
    context["nav_active"] = "logbook"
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
            session.datetime = localize_to_utc(session.datetime, spot)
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
            obj.datetime = localize_to_utc(obj.datetime, session.surfspot)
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

    if not can_edit_spot(request.user, spot):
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

    if not can_edit_spot(request.user, spot):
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
            "min_sessions_for_suggest": MIN_SESSIONS_FOR_SUGGEST,
            "sessions_until_suggest": max(0, MIN_SESSIONS_FOR_SUGGEST - session_count),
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
            "min_sessions_for_suggest": MIN_SESSIONS_FOR_SUGGEST,
            "sessions_until_suggest": max(0, MIN_SESSIONS_FOR_SUGGEST - session_count),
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
            "min_sessions_for_suggest": MIN_SESSIONS_FOR_SUGGEST,
            "sessions_until_suggest": max(0, MIN_SESSIONS_FOR_SUGGEST - session_count),
            "edit_mode": True,
        },
    )


@login_required
def spot_check_create(request, spot_id):
    """Create a quick spot check observation."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if spot.created_by != request.user and spot.visibility != "public":
        messages.error(request, "You do not have permission to check this spot.")
        return redirect("surf:spot_list")

    spot_tz = get_spot_timezone(spot)

    if request.method == "POST":
        form = SurfSpotCheckForm(request.POST)
        if form.is_valid():
            spot_check = form.save(commit=False)
            spot_check.surfspot = spot
            spot_check.user = request.user
            spot_check.datetime = localize_to_utc(spot_check.datetime, spot)
            spot_check.save()
            messages.success(request, f"Spot check at {spot.name} saved.")
            return redirect("surf:spot_check_detail", spot_check_id=spot_check.id)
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
    return render(request, "surf/spot_check_create.html", context)


@login_required
def spot_check_detail(request, spot_check_id):
    """Display spot check details with weather context."""
    spot_check = get_object_or_404(
        SurfSpotCheck.objects.select_related("surfspot"),
        id=spot_check_id,
        user=request.user,
    )
    context = get_spot_check_detail_context(spot_check)
    context["nav_active"] = "spots"
    return render(request, "surf/spot_check_detail.html", context)


@login_required
def spot_check_edit(request, spot_check_id):
    """Edit a spot check."""
    spot_check = get_object_or_404(
        SurfSpotCheck.objects.select_related("surfspot"),
        id=spot_check_id,
        user=request.user,
    )
    spot_tz = get_spot_timezone(spot_check.surfspot)

    if request.method == "POST":
        form = SurfSpotCheckForm(request.POST, instance=spot_check)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.datetime = localize_to_utc(obj.datetime, spot_check.surfspot)
            obj.save()
            messages.success(request, "Spot check updated.")
            return redirect("surf:spot_check_detail", spot_check_id=spot_check.id)
    else:
        form = SurfSpotCheckForm(instance=spot_check)
        local_dt = spot_check.datetime.astimezone(spot_tz)
        form.initial["datetime"] = local_dt.strftime("%Y-%m-%dT%H:%M")

    context = {
        "form": form,
        "spot_check": spot_check,
        "spot": spot_check.surfspot,
        "spot_tz": spot_tz,
        "nav_active": "spots",
    }
    return render(request, "surf/spot_check_edit.html", context)


@login_required
@require_http_methods(["POST"])
def spot_check_delete(request, spot_check_id):
    """Delete a spot check."""
    spot_check = get_object_or_404(SurfSpotCheck, id=spot_check_id, user=request.user)
    spot_id = spot_check.surfspot_id
    spot_check.delete()
    messages.success(request, "Spot check deleted.")

    referer = request.META.get("HTTP_REFERER")
    if referer:
        return redirect(referer)
    return redirect("surf:spot_detail", spot_id=spot_id)


@login_required
def convert_spot_check_to_session(request, spot_check_id):
    """Convert a spot check into a full surf session."""
    spot_check = get_object_or_404(
        SurfSpotCheck.objects.select_related("surfspot"),
        id=spot_check_id,
        user=request.user,
    )
    spot = spot_check.surfspot
    spot_tz = get_spot_timezone(spot)

    if request.method == "POST":
        form = SurfSessionForm(request.POST)
        if form.is_valid():
            session = form.save(commit=False)
            session.surfspot = spot
            session.user = request.user
            session.datetime = localize_to_utc(session.datetime, spot)
            session.save()
            spot_check.delete()
            messages.success(
                request, f"Spot check converted to session at {spot.name}."
            )
            return redirect("surf:session_detail", session_id=session.id)
    else:
        # Pre-fill form with spot check data in spot-local timezone
        local_dt = spot_check.datetime.astimezone(spot_tz)
        form = SurfSessionForm(
            initial={
                "datetime": local_dt.strftime("%Y-%m-%dT%H:%M"),
                "wave_size": spot_check.wave_size,
                "surf_condition_rating": spot_check.surf_condition_rating,
                "crowd_rating": spot_check.crowd_rating,
                "comment": spot_check.comment,
            }
        )

    context = {
        "form": form,
        "spot": spot,
        "spot_check": spot_check,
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
