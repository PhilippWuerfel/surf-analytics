"""
surf.views.py
"""
import csv

from django.contrib.auth.decorators import login_required

# from pydantic import TypeAdapter
from django.forms import formset_factory
from django.shortcuts import redirect, render
from pydantic import TypeAdapter

# from surf.schemas import SurfSessionSchema
from .forms import CsvForm, SurfSessionForm, SurfSpotForm
from .models import SurfSession

# from .models import WeatherData


@login_required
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


@login_required
def add_surf_sessions(request):
    template_name = "manage_surf_sessions.html"
    formset_class = formset_factory(SurfSessionForm, extra=0)

    if request.method == "POST":
        # preload formset with SurfSession model data from request formset_data
        formset = formset_class(request.POST)

        if formset.is_valid():
            # Iterate through the forms in the formset
            for form in formset:
                if form.is_valid():
                    # TODO make sure to not upload duplicates with same datetime for this user
                    # Save the valid form data to the database
                    surf_session = form.save(commit=False)
                    surf_session.user = request.user
                    surf_session.save()
        else:
            return render(request, template_name, {"formset": formset})

        return redirect("home")

    formset_data = request.session.get("formset_data", [])
    # preload formset with SurfSession model data from CsvForm
    formset = formset_class(initial=formset_data)

    return render(request, template_name, {"formset": formset})


@login_required
def upload_surf_sessions_csv(request):
    template_name = "upload_surf_sessions_csv.html"

    if request.method == "POST":
        form = CsvForm(request.POST)

        # Process the uploaded CSV file
        uploaded_file = request.FILES["csv_file"]
        if not uploaded_file.name.endswith(".csv"):
            return render(
                request,
                template_name,
                {"form": form, "error_message": "Please upload a valid CSV file."},
            )
        # Process the CSV file and create SurfSession objects
        csv_data = csv.DictReader(uploaded_file.read().decode("utf-8").splitlines())
        surf_sessions = []
        for row in csv_data:
            if row["Activity Type"] == "Surfing":
                # Map CSV columns to SurfSession model fields

                surf_session = SurfSession(
                    # user=CustomUser.objects.get(pk=request.user.pk)
                    # user=request.user,
                    datetime=row["Date"],
                    favorite=TypeAdapter(bool).validate_python(row["Favorite"]),
                    # favorite=row["Favorite"],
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
        template_name,
        {"form": form},
    )


def attach_weather_to_surf_sessions():
    pass


@login_required
def analyze_surf_sessions(request):
    """Let the user select surf session for analytics."""
    # TODO consider renaming: select surf session and than another view to display analysis for specific surf session
    template_name = "analyze_surf_sessions.html"

    surf_sessions = SurfSession.objects.filter(user=request.user)
    # TODO attach weather data to surf sessions (+ trigger forecast retrieval if not available)

    context = {"surf_sessions": surf_sessions}

    return render(request, template_name, context)


@login_required
def forecast_surf_sessions(request):
    template_name = "forecast_surf_sessions.html"
    # TODO
    return render(request, template_name)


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
