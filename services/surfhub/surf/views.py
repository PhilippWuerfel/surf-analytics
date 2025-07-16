from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import CSVUploadForm, SessionEditForm
from .models import SurfSession, SurfSpot
from .services import recommendation_service
from .utils import process_garmin_csv_upload, process_garmin_csv_upload_for_spot

User = get_user_model()


@login_required
def home(request):
    """Home dashboard with daily top 5 surf spots"""
    # Get top recommended spots for the user
    top_spots = recommendation_service.get_top_spots_for_user(request.user, limit=5)

    context = {
        "top_spots": top_spots,
        "user": request.user,
    }
    return render(request, "surf/home.html", context)


@login_required
def spot_list(request):
    """Display surf spots with persona-adaptive UI and live conditions"""
    # Get all spots with live conditions
    spots = SurfSpot.objects.all().order_by("name")

    # Get condition data for each spot
    spots_with_conditions = []
    for spot in spots:
        try:
            # Get current conditions
            conditions = recommendation_service.weather_service.get_current_conditions(
                spot.name,
                latitude=float(spot.latitude) if spot.latitude else None,
                longitude=float(spot.longitude) if spot.longitude else None,
            )
            score = recommendation_service.weather_service.calculate_spot_score(
                conditions
            )
            user_score = recommendation_service._apply_user_preferences(
                spot, request.user, score
            )

            # Format conditions for display
            formatted_conditions = recommendation_service._format_conditions_for_user(
                conditions, request.user
            )

            spots_with_conditions.append(
                {
                    "spot": spot,
                    "conditions": formatted_conditions,
                    "score": user_score,
                    "indicator": recommendation_service._get_condition_indicator(
                        user_score
                    ),
                    "user_sessions_count": SurfSession.objects.filter(
                        user=request.user, surfspot=spot
                    ).count(),
                }
            )
        except Exception:
            # Fallback if conditions can't be retrieved
            spots_with_conditions.append(
                {
                    "spot": spot,
                    "conditions": recommendation_service._get_fallback_conditions(
                        request.user
                    ),
                    "score": 5.0,
                    "indicator": "🟡",
                    "user_sessions_count": SurfSession.objects.filter(
                        user=request.user, surfspot=spot
                    ).count(),
                }
            )

    # Sort by score (best conditions first)
    spots_with_conditions.sort(key=lambda x: x["score"], reverse=True)

    context = {
        "spots_with_conditions": spots_with_conditions,
        "total_spots": len(spots_with_conditions),
        "user": request.user,
    }
    return render(request, "surf/spot_list.html", context)


@login_required
def spot_map(request):
    """Display interactive map of all surf spots"""
    # Get all spots with their conditions
    spots = SurfSpot.objects.all()

    # Get condition data for each spot
    spots_with_conditions = []
    for spot in spots:
        try:
            # Get current conditions
            conditions = recommendation_service.weather_service.get_current_conditions(
                spot.name,
                latitude=float(spot.latitude) if spot.latitude else None,
                longitude=float(spot.longitude) if spot.longitude else None,
            )
            score = recommendation_service.weather_service.calculate_spot_score(
                conditions
            )
            user_score = recommendation_service._apply_user_preferences(
                spot, request.user, score
            )

            spots_with_conditions.append(
                {
                    "spot": spot,
                    "score": user_score,
                    "indicator": recommendation_service._get_condition_indicator(
                        user_score
                    ),
                    "user_sessions_count": SurfSession.objects.filter(
                        user=request.user, surfspot=spot
                    ).count(),
                    "conditions": recommendation_service._format_conditions_for_user(
                        conditions, request.user
                    ),
                }
            )
        except Exception:
            # Fallback if conditions can't be retrieved
            spots_with_conditions.append(
                {
                    "spot": spot,
                    "score": 5.0,
                    "indicator": "🟡",
                    "user_sessions_count": SurfSession.objects.filter(
                        user=request.user, surfspot=spot
                    ).count(),
                    "conditions": recommendation_service._get_fallback_conditions(
                        request.user
                    ),
                }
            )

    context = {
        "spots_with_conditions": spots_with_conditions,
        "user": request.user,
    }
    return render(request, "surf/spot_map.html", context)


@login_required
def spot_detail(request, spot_id):
    """Display surf spot details with weather data"""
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
    """Display user's surf sessions"""
    sessions = SurfSession.objects.filter(user=request.user).order_by("-datetime")

    context = {
        "sessions": sessions,
        "total_sessions": sessions.count(),
    }
    return render(request, "surf/session_list.html", context)


@login_required
def session_detail(request, session_id):
    """Display surf session details"""
    session = get_object_or_404(SurfSession, id=session_id, user=request.user)

    # Get individual rides for this session
    rides = session.rides.all().order_by("wave_number")

    context = {
        "session": session,
        "rides": rides,
        "total_rides": rides.count(),
    }
    return render(request, "surf/session_detail.html", context)


@require_http_methods(["GET"])
def spot_weather_api(request, spot_id):
    """API endpoint for weather data (HTMX)"""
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
    """Handle CSV file upload for Garmin data"""
    if request.method == "POST":
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = form.cleaned_data["csv_file"]
            csv_type = form.cleaned_data["csv_type"]

            # Read file content
            csv_content = csv_file.read().decode("utf-8")

            # Process the CSV
            results = process_garmin_csv_upload(request.user, csv_content, csv_type)

            if results["success"]:
                messages.success(
                    request,
                    f"Successfully imported {results['sessions_created']} session(s) "
                    f"and {results['rides_created']} ride(s).",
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
    """Handle CSV file upload for a specific spot"""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    if request.method == "POST":
        form = CSVUploadForm(request.POST, request.FILES)
        if form.is_valid():
            csv_file = form.cleaned_data["csv_file"]
            csv_type = form.cleaned_data["csv_type"]

            # Read file content
            csv_content = csv_file.read().decode("utf-8")

            # Process the CSV with the specific spot
            results = process_garmin_csv_upload_for_spot(
                request.user, csv_content, csv_type, spot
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
    """Edit surf session details"""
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
