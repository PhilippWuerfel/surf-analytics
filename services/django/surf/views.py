# views.py
import csv

from django.core import serializers

# from pydantic import TypeAdapter
from django.forms import formset_factory
from django.shortcuts import redirect, render

# from surf.schemas import SurfSessionSchema
from .forms import CsvForm, SurfRideForm, SurfSessionForm, SurfSpotForm
from .models import SurfSession

# from .models import WeatherData


def add_surf_spot(request):
    template_name = "add_surf_spot.html"

    if request.method == "POST":
        form = SurfSpotForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect("home")
    else:
        form = SurfSpotForm()
    return render(request, template_name, {"form": form})


def add_surf_sessions(request):
    template_name = "manage_surf_sessions.html"

    if request.method == "POST":
        # preload formset with SurfSession model data from request formset_data
        SurfSessionFormset = formset_factory(SurfSessionForm, extra=0)
        formset = SurfSessionFormset(request.POST)
        if formset.is_valid():
            # Iterate through the forms in the formset
            for form in formset:
                if form.is_valid():
                    # Save the valid form data to the database
                    form.save()
        else:
            return render(request, template_name, {"formset": formset})

        return redirect("home")

    formset_data = request.session.get("formset_data", [])
    # preload formset with SurfSession model data from CsvForm
    SurfSessionFormset = formset_factory(SurfSessionForm, extra=0)
    formset = SurfSessionFormset(initial=formset_data)
    return render(request, template_name, {"formset": formset})


def upload_surf_sessions_csv(request):
    # TODO attach user and handle permissions
    if request.method == "POST":
        form = CsvForm(request.POST)

        # Process the uploaded CSV file
        uploaded_file = request.FILES["csv_file"]
        if not uploaded_file.name.endswith(".csv"):
            return render(
                request,
                "upload_surf_sessions_csv.html",
                {"form": form, "error_message": "Please upload a valid CSV file."},
            )
        # Process the CSV file and create SurfSession objects
        csv_data = csv.DictReader(uploaded_file.read().decode("utf-8").splitlines())
        surf_sessions = []
        for row in csv_data:
            if row["Activity Type"] == "Surfing":
                # Map CSV columns to SurfSession model fields

                surf_session = SurfSession(
                    # surfspot=row["Surf Spot"],
                    datetime=row["Date"],
                    # favorite=TypeAdapter(bool).validate_python(row["Favorite"]),
                    favorite=row["Favorite"],
                    title=row["Title"],
                    distance=float(row["Distance"].replace(",", ".")),
                    calories=row["Calories"],
                    session_time=row["Session Time"],
                    avg_hr=row["Avg HR"],
                    max_hr=row["Max HR"],
                    aerobic_te=float(row["Aerobic TE"].replace(",", ".")),
                    avg_speed=float(row["Avg Speed"].replace(",", ".")),
                    max_speed=float(row["Max Speed"].replace(",", ".")),
                    total_waves=row["Total Waves"],
                    longest_wave=float(row["Longest Wave"].replace(",", ".")),
                    surf_time=row["Surf Time"],
                    surf_distance=float(row["Total Surf Distance"].replace(",", ".")),
                    avg_surf_speed=float(row["Avg Surf Speed"].replace(",", ".")),
                    moving_time=row["Moving Time"],
                    elapsed_time=row["Elapsed Time"],
                )
                # schema = SurfSessionSchema.parse_obj(surf_session)
                # surf_session_dict = schema.dict()

                surf_session_dict = surf_session.__dict__
                # pop _state as not json serializable
                surf_session_dict.pop("_state")

                surf_sessions.append(surf_session_dict)
        # store formset in session data before redirect
        request.session["formset_data"] = surf_sessions
        return redirect("add_surf_sessions")

    else:
        form = CsvForm()

    return render(
        request,
        "upload_surf_sessions_csv.html",
        {"form": form},
    )


# --------------


def upload_surf_session_and_ride(request):
    if request.method == "POST":
        session_form = SurfSessionForm(request.POST)
        ride_form = SurfRideForm(request.POST)

        if session_form.is_valid() and ride_form.is_valid():
            session = session_form.save()
            ride = ride_form.save(commit=False)
            ride.surfsession = session
            ride.save()
            return redirect("home")
    else:
        session_form = SurfSessionForm()
        ride_form = SurfRideForm()

    return render(
        request,
        "upload_surf_session_and_ride.html",
        {"session_form": session_form, "ride_form": ride_form},
    )


# def retrieve_weather_data(request):
#     # Make an API call to stormglass.io and retrieve weather data
#     api_url = 'https://api.stormglass.io/v2/weather'
#     params = {
#         'lat': YOUR_LATITUDE,
#         'lng': YOUR_LONGITUDE,
#         'params': 'all',
#     }
#     headers = {
#         'Authorization': 'Bearer YOUR_API_KEY',  # Replace with your API key
#     }
#     response = requests.get(api_url, params=params, headers=headers)

#     if response.status_code == 200:
#         weather_data = response.json()
#         # Save the retrieved data to your WeatherData model
#         WeatherData.objects.create(
#             surfspot=surfspot_object,
#             source=source_object,
#             datetime=weather_data['time'],
#             # ... populate other fields from the API response ...
#         )
#         return render(request, 'weather_data.html', {'weather_data': weather_data})
#     else:
#         return render(request, 'error.html', {'error_message': 'Failed to retrieve weather data'})
