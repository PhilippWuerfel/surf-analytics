from __future__ import annotations

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.safestring import mark_safe
from django.views.decorators.http import require_http_methods

from surfhub.units import convert_value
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
    DEFAULT_WEIGHTS,
    can_edit_spot,
    can_view_spot,
    derive_spot_preferences,
    find_overlapping_session,
    get_filtered_sessions,
    get_filtered_spots,
    get_forecast_day_context,
    get_insights_tab_context,
    get_missing_dimensions,
    get_session_detail_context,
    get_spot_check_detail_context,
    get_spot_detail_forecast_context,
    get_suggest_threshold_context,
    localize_to_utc,
    process_garmin_csv_upload_for_spot,
)
from .utils import format_local_datetime, get_spot_timezone, paginate_queryset

User = get_user_model()


def _weight_context(prefs: UserSurfSpotPreferences) -> dict:
    """Build weight display context for the preferences partial."""
    display = {k: round(getattr(prefs, f"weight_{k}")) for k in DEFAULT_WEIGHTS}
    defaults = {k: round(v * 100) for k, v in DEFAULT_WEIGHTS.items()}
    return {"weight_display": display, "default_weights": defaults}


@login_required
def home(request: HttpRequest) -> HttpResponse:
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
def spot_list(request: HttpRequest) -> HttpResponse:
    """Display surf spots with persona-adaptive UI and live surf conditions."""
    context = get_filtered_spots(request.user, request.GET)
    context["user"] = request.user
    context["nav_active"] = "spots"
    return render(request, "surf/spot_list.html", context)


@login_required
def spot_map(request: HttpRequest) -> HttpResponse:
    """Display interactive map of all surf spots with optional filtering."""
    context = get_filtered_spots(request.user, request.GET)
    context["user"] = request.user
    context["nav_active"] = "map"
    return render(request, "surf/spot_map.html", context)


@login_required
def spot_detail(request: HttpRequest, spot_id: int) -> HttpResponse:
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
def spot_forecast_day(
    request: HttpRequest, spot_id: int, day_date: str
) -> HttpResponse:
    """HTMX endpoint: return forecast visualization partial for a specific day."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
        return render(
            request,
            "surf/includes/conditions_viz.html",
            {
                "forecast_json": "{}",
                "has_data": False,
            },
        )

    context = get_forecast_day_context(spot, day_date, request.user)
    return render(request, "surf/includes/conditions_viz.html", context)


@login_required
def spot_tab_insights(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: return Insights tab content for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return HttpResponse("")

    context = get_insights_tab_context(spot, request.user)
    return render(request, "surf/includes/insights_tab_partial.html", context)


@login_required
def spot_tab_log(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: return Log tab content for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return HttpResponse("")

    return render(
        request,
        "surf/includes/log_tab_partial.html",
        {"spot": spot},
    )


@login_required
def spot_log_sessions(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: paginated sessions for a spot's log tab."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return HttpResponse("")

    spot_tz = get_spot_timezone(spot)
    sessions = spot.sessions.filter(user=request.user).order_by("-datetime")
    page_obj, pag_ctx = paginate_queryset(sessions, request, 5)

    return render(
        request,
        "surf/includes/log_session_rows.html",
        {"spot": spot, "spot_tz": spot_tz, "sessions": page_obj, **pag_ctx},
    )


@login_required
def spot_log_spot_checks(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: paginated spot checks for a spot's log tab."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return HttpResponse("")

    spot_tz = get_spot_timezone(spot)
    spot_checks = spot.checks.filter(user=request.user).order_by("-datetime")
    page_obj, pag_ctx = paginate_queryset(spot_checks, request, 5)

    return render(
        request,
        "surf/includes/log_spot_check_rows.html",
        {"spot": spot, "spot_tz": spot_tz, "spot_checks": page_obj, **pag_ctx},
    )


@login_required
def session_list(request: HttpRequest) -> HttpResponse:
    """Display user's surf sessions with filtering and sorting."""
    context = get_filtered_sessions(request.user, request.GET)
    page_obj, pag_ctx = paginate_queryset(context.pop("sessions"), request, 20)

    context["sessions"] = page_obj
    context.update(pag_ctx)

    # HTMX pagination: return rows partial only
    if request.headers.get("HX-Request"):
        return render(
            request,
            "surf/includes/session_list_rows.html",
            {"sessions": page_obj, **pag_ctx},
        )

    context["nav_active"] = "logbook"
    return render(request, "surf/session_list.html", context)


@login_required
def spot_check_list(request: HttpRequest) -> HttpResponse:
    """HTMX endpoint: paginated spot checks for the session list page."""
    spot_checks = SurfSpotCheck.objects.filter(user=request.user).select_related(
        "surfspot"
    )
    surf_spot_filter = request.GET.get("surf_spot", "")
    if surf_spot_filter:
        spot_checks = spot_checks.filter(surfspot__name__icontains=surf_spot_filter)
    spot_checks = spot_checks.order_by("-datetime")
    page_obj, pag_ctx = paginate_queryset(spot_checks, request, 20)

    return render(
        request,
        "surf/includes/spot_check_list_rows.html",
        {"spot_checks": page_obj, **pag_ctx},
    )


_TRACKING_CONVERT_FIELDS = [
    "distance",
    "surf_distance",
    "avg_speed",
    "max_speed",
    "avg_surf_speed",
    "longest_wave",
]


def _warn_if_overlap(
    request: HttpRequest,
    user,
    spot,
    start_dt,
    duration=None,
    exclude_id: int | None = None,
) -> bool:
    """Check for overlapping session. If found, add warning message."""
    overlap = find_overlapping_session(
        user=user,
        spot=spot,
        start_dt=start_dt,
        duration=duration,
        exclude_id=exclude_id,
    )
    if overlap:
        url = reverse("surf:session_detail", args=[overlap.id])
        messages.warning(
            request,
            mark_safe(  # noqa: S308 — url from reverse(), safe
                f"A session already exists in this time range"
                f' — <a href="{url}" class="underline font-medium">view existing session</a>.'
            ),
        )
    return overlap is not None


@login_required
def session_detail(request: HttpRequest, session_id: int) -> HttpResponse:
    """Display surf session details."""
    session = get_object_or_404(
        SurfSession.objects.select_related("surfspot"), id=session_id, user=request.user
    )
    context = get_session_detail_context(session)
    context["nav_active"] = "logbook"

    # Convert tracking metrics for user's preferred unit system
    unit_system = getattr(request.user, "preferred_units", "metric")
    tracking_display = {}
    for field in _TRACKING_CONVERT_FIELDS:
        val = getattr(session, field, None)
        tracking_display[field] = convert_value(val, field, unit_system)
    context["tracking_display"] = tracking_display

    return render(request, "surf/session_detail.html", context)


@login_required
def spot_csv_upload(request: HttpRequest, spot_id: int) -> HttpResponse:
    """Handle CSV file upload for a specific spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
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
                sessions_merged = results.get("sessions_merged", 0)
                sessions_skipped = results.get("sessions_skipped", 0)

                # Build success message
                parts = []
                if sessions_created > 0:
                    parts.append(f"Created {sessions_created} new session(s)")
                if sessions_merged > 0:
                    parts.append(f"Merged {sessions_merged} session(s)")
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
def session_create(request: HttpRequest, spot_id: int) -> HttpResponse:
    """Create a new surf session for a specific spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
        messages.error(request, "You do not have permission to add sessions here.")
        return redirect("surf:spot_list")

    if request.method == "POST":
        form = SurfSessionForm(request.POST)
        if form.is_valid():
            session = form.save(commit=False)
            session.surfspot = spot
            session.user = request.user
            session.datetime = localize_to_utc(session.datetime, spot)

            if _warn_if_overlap(
                request,
                request.user,
                spot,
                session.datetime,
                duration=session.elapsed_time or session.session_time,
            ):
                return redirect("surf:spot_detail", spot_id=spot.id)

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
def session_edit(request: HttpRequest, session_id: int) -> HttpResponse:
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

            if _warn_if_overlap(
                request,
                request.user,
                session.surfspot,
                obj.datetime,
                duration=obj.elapsed_time or obj.session_time,
                exclude_id=session.pk,
            ):
                return redirect("surf:session_detail", session_id=session.id)

            obj.save()
            messages.success(request, "Session updated successfully.")
            return redirect("surf:session_detail", session_id=session.id)
    else:
        form = SurfSessionForm(instance=session)
        form.initial["datetime"] = format_local_datetime(session.datetime, spot_tz)

    context = {
        "form": form,
        "session": session,
        "title": f"Edit {session.title or session.surfspot.name}",
        "nav_active": "logbook",
    }
    return render(request, "surf/session_edit.html", context)


@login_required
@require_http_methods(["POST"])
def session_delete(request: HttpRequest, session_id: int) -> HttpResponse:
    """Delete surf session."""
    session = get_object_or_404(SurfSession, id=session_id, user=request.user)

    session_title = session.title or session.surfspot.name
    session.delete()

    messages.success(request, f"Session '{session_title}' deleted successfully.")
    return redirect("surf:session_list")


@login_required
@require_http_methods(["POST"])
def session_bulk_delete(request: HttpRequest) -> HttpResponse:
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
def spot_create(request: HttpRequest) -> HttpResponse:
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
def spot_delete(request: HttpRequest, spot_id: int) -> HttpResponse:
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
def spot_edit(request: HttpRequest, spot_id: int) -> HttpResponse:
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
def spot_preferences_edit(request: HttpRequest, spot_id: int) -> HttpResponse:
    """Edit user's condition preferences for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
        messages.error(
            request, "You do not have permission to edit preferences for this spot."
        )
        return redirect("surf:spot_list")

    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)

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
def spot_preferences_partial(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX partial: display or edit preferences inline on spot_detail."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return render(request, "surf/includes/spot_preferences_partial.html", {})

    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)
    edit_mode = request.GET.get("edit") == "1"

    return render(
        request,
        "surf/includes/spot_preferences_partial.html",
        {
            "spot": spot,
            "prefs": prefs,
            **get_suggest_threshold_context(spot, request.user),
            "edit_mode": edit_mode,
            "missing_dimensions": ", ".join(get_missing_dimensions(prefs)),
            **_weight_context(prefs),
        },
    )


@login_required
@require_http_methods(["POST"])
def spot_favorite_toggle(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: toggle favorite status for a spot."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)
    prefs.is_favorite = not prefs.is_favorite
    prefs.save(update_fields=["is_favorite"])
    return render(
        request,
        "surf/includes/spot_favorite_star.html",
        {"spot": spot, "is_favorite": prefs.is_favorite},
    )


@login_required
@require_http_methods(["POST"])
def spot_notes_save(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: save user notes for a spot and return display partial."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)
    prefs.notes = request.POST.get("notes", "").strip()
    prefs.save(update_fields=["notes"])
    return render(
        request,
        "surf/includes/spot_notes_partial.html",
        {"spot": spot, "prefs": prefs},
    )


@login_required
@require_http_methods(["POST"])
def spot_preferences_save(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: save preferences and return display partial."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return render(request, "surf/includes/spot_preferences_partial.html", {})

    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)

    # Auto-derive flags (checkboxes: present in POST = checked = True)
    prefs.auto_derive_preferences = "auto_derive_preferences" in request.POST
    prefs.auto_derive_weights = "auto_derive_weights" in request.POST

    # Condition ranges: auto-derive ON → server-side reset; OFF → read from POST
    if prefs.auto_derive_preferences:
        suggestions = derive_spot_preferences(spot, request.user)
        if suggestions:
            for field, value in suggestions.items():
                setattr(prefs, field, value)
        # No suggestions (insufficient sessions) → keep current DB values
    else:
        range_fields = [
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
            "best_sea_level_min",
            "best_sea_level_max",
        ]
        for field in range_fields:
            value = request.POST.get(field)
            setattr(prefs, field, float(value) if value else None)
        prefs.best_tide = request.POST.get("best_tide", "") or ""

    # Weights: auto-derive ON → apply defaults; OFF → read from POST
    if prefs.auto_derive_weights:
        for k, v in DEFAULT_WEIGHTS.items():
            setattr(prefs, f"weight_{k}", round(v * 100))
    else:
        weight_fields = [
            "weight_swell_direction",
            "weight_swell_size",
            "weight_swell_period",
            "weight_wind_direction",
            "weight_wind_speed",
            "weight_tide",
        ]
        for field in weight_fields:
            value = request.POST.get(field)
            if value:
                setattr(prefs, field, float(value))
    prefs.save()

    return render(
        request,
        "surf/includes/spot_preferences_partial.html",
        {
            "spot": spot,
            "prefs": prefs,
            **get_suggest_threshold_context(spot, request.user),
            "edit_mode": False,
            "missing_dimensions": ", ".join(get_missing_dimensions(prefs)),
            **_weight_context(prefs),
        },
    )


@login_required
def spot_preferences_suggest(request: HttpRequest, spot_id: int) -> HttpResponse:
    """HTMX endpoint: derive preferences from session history and return edit partial with suggested values."""
    spot = get_object_or_404(SurfSpot, id=spot_id)
    if not can_view_spot(request.user, spot):
        return render(request, "surf/includes/spot_preferences_partial.html", {})

    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)

    suggestions = derive_spot_preferences(spot, request.user)
    if suggestions:
        # In-memory only — user reviews suggested values, then clicks Save
        for field, value in suggestions.items():
            setattr(prefs, field, value)
        for k, v in DEFAULT_WEIGHTS.items():
            setattr(prefs, f"weight_{k}", round(v * 100))
        # Show enabled inputs so user can review/tweak before saving
        prefs.auto_derive_preferences = False
        prefs.auto_derive_weights = False

    return render(
        request,
        "surf/includes/spot_preferences_partial.html",
        {
            "spot": spot,
            "prefs": prefs,
            **get_suggest_threshold_context(spot, request.user),
            "edit_mode": True,
            **_weight_context(prefs),
        },
    )


@login_required
def spot_check_create(request: HttpRequest, spot_id: int) -> HttpResponse:
    """Create a quick spot check observation."""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if not can_view_spot(request.user, spot):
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
        form = SurfSpotCheckForm(
            initial={"datetime": format_local_datetime(timezone.now(), spot_tz)}
        )

    context = {
        "form": form,
        "spot": spot,
        "spot_tz": spot_tz,
        "nav_active": "spots",
    }
    return render(request, "surf/spot_check_create.html", context)


@login_required
def spot_check_detail(request: HttpRequest, spot_check_id: int) -> HttpResponse:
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
def spot_check_edit(request: HttpRequest, spot_check_id: int) -> HttpResponse:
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
        form.initial["datetime"] = format_local_datetime(spot_check.datetime, spot_tz)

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
def spot_check_delete(request: HttpRequest, spot_check_id: int) -> HttpResponse:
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
def convert_spot_check_to_session(
    request: HttpRequest, spot_check_id: int
) -> HttpResponse:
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

            if _warn_if_overlap(
                request,
                request.user,
                spot,
                session.datetime,
                duration=session.elapsed_time or session.session_time,
            ):
                return redirect("surf:spot_check_convert", spot_check_id=spot_check.id)

            session.save()
            spot_check.delete()
            messages.success(
                request, f"Spot check converted to session at {spot.name}."
            )
            return redirect("surf:session_detail", session_id=session.id)
    else:
        form = SurfSessionForm(
            initial={
                "datetime": format_local_datetime(spot_check.datetime, spot_tz),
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


def imprint(request: HttpRequest) -> HttpResponse:
    """Display imprint page."""
    return render(request, "imprint.html")


def privacy(request: HttpRequest) -> HttpResponse:
    """Display privacy policy page."""
    return render(request, "privacy.html")


def about(request: HttpRequest) -> HttpResponse:
    """Display about page."""
    return render(request, "about.html")


@login_required
def plan(request: HttpRequest) -> HttpResponse:
    """Surf trip planner — map-based search for best conditions nearby."""
    return render(
        request,
        "surf/plan.html",
        {"nav_active": "plan", "user_units": request.user.preferred_units},
    )


@login_required
@require_http_methods(["POST"])
def plan_results(request: HttpRequest) -> HttpResponse:
    """HTMX endpoint: search spots in radius and return scored matrix."""
    from datetime import date, timedelta

    from surfhub.units import CONVERSIONS, get_unit_label

    from .services.trip_planner import find_spots_in_radius, score_spots_for_trip

    try:
        center_lat = float(request.POST.get("lat", ""))
        center_lng = float(request.POST.get("lng", ""))
        radius_km = float(request.POST.get("radius", "100"))
        num_days = int(request.POST.get("days", "3"))
    except (ValueError, TypeError):
        return render(
            request,
            "surf/includes/plan_results.html",
            {"error": "Please set a location on the map."},
        )

    num_days = min(num_days, 7)
    today = date.today()
    spots = find_spots_in_radius(request.user, center_lat, center_lng, radius_km)
    ranked, _discover = score_spots_for_trip(spots, today, num_days, request.user)

    # Build day headers
    day_headers = []
    for i in range(num_days):
        d = today + timedelta(days=i)
        label = "Today" if i == 0 else d.strftime("%a %-d")
        day_headers.append({"iso": d.isoformat(), "label": label})

    # Convert distance for display based on user's unit preference
    unit_system = getattr(request.user, "preferred_units", "metric")
    distance_unit = get_unit_label("distance", unit_system)
    if unit_system == "imperial":
        to_mi = CONVERSIONS["distance"]
        for spot in ranked:
            spot.distance_km = round(to_mi(spot.distance_km), 1)

    return render(
        request,
        "surf/includes/plan_results.html",
        {
            "ranked": ranked,
            "day_headers": day_headers,
            "distance_unit": distance_unit,
            "num_cols": 2 + len(day_headers),
        },
    )
