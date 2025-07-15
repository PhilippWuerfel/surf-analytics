from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import get_user_model
from django.contrib import messages
from django.http import JsonResponse
from django.views.decorators.http import require_http_methods
from .models import SurfSpot, SurfSession, SurfRide
from .forms import CSVUploadForm
from .utils import process_garmin_csv_upload

User = get_user_model()


@login_required
def spot_list(request):
    """Display surf spots with persona-adaptive UI"""
    spots = SurfSpot.objects.all().order_by("name")

    context = {
        "spots": spots,
        "total_spots": spots.count(),
    }
    return render(request, "surf/spot_list.html", context)


@login_required
def spot_detail(request, spot_id):
    """Display surf spot details with weather data"""
    spot = get_object_or_404(SurfSpot, id=spot_id)

    # Get recent weather data
    recent_weather = spot.weather_data.all()[:10]

    # Get recent sessions for this spot
    recent_sessions = spot.sessions.all()[:5]

    context = {
        "spot": spot,
        "recent_weather": recent_weather,
        "recent_sessions": recent_sessions,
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
