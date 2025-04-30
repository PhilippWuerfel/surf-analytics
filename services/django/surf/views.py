"""
surf.views.py
"""
import csv
import os

import arrow
import requests
from django.contrib.auth.decorators import login_required

# from pydantic import TypeAdapter
from django.forms import formset_factory
from django.shortcuts import redirect, render
from pydantic import TypeAdapter

# from surf.schemas import SurfSessionSchema
from .forms import CsvForm, SurfSessionForm, SurfSpotForm
from .models import Source, SurfSession, SurfSpot, WeatherData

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


def attach_weather_to_surf_sessions(surf_sessions):
    # TODO validate limit
    WEATHER_API_CALL_DAYS_LIMIT = 14

    surf_sessions_weather_attached = []
    surf_spots = {}

    # collect surf_spots and datetime ranged for weather data api calls
    for surf_session in surf_sessions:
        if surf_session.surfspot.name not in surf_spots:
            # surf_spot not yet key of surf_spots -> create
            surf_spot_dict_ = surf_session.surfspot.__dict__
            surf_spot_dict_["datetimes"] = [surf_session.datetime]
            surf_spots[surf_session.surfspot.name] = surf_spot_dict_
        else:
            # surf_spot already key of surf_spots -> append
            surf_spots[surf_session.surfspot.name]["datetimes"].append(
                surf_session.datetime
            )

    # prepare api call by selecting valid datetime ranges
    weather_api_calls = []
    for _, surf_spot_dict_ in surf_spots.items():
        # validate if historical datetime ranges where already requested to weather api service
        missing_datetimes_ = []
        for weather_datetime in surf_spot_dict_["datetimes"]:
            db_weather_data = WeatherData.objects.filter(
                surfspot__id=surf_spot_dict_["id"],
                datetime__year=weather_datetime.year,
                datetime__month=weather_datetime.month,
                datetime__day=weather_datetime.day,
            )
            if not db_weather_data:
                # weather data api call required
                missing_datetimes_.append(weather_datetime)

        if missing_datetimes_:
            # TODO consider performance improvements and not just basic min/max missing_datetimes_ range
            weather_api_calls.append(
                {
                    "surfspot": surf_spot_dict_["name"],
                    "surfspot_id": surf_spot_dict_["id"],
                    "lat": surf_spot_dict_["latitude"],
                    "lng": surf_spot_dict_["longitude"],
                    "start": min(missing_datetimes_),
                    "end": max(missing_datetimes_),
                    # "start": min(surf_spot_dict_["datetimes"]),
                    # "end": max(surf_spot_dict_["datetimes"]),
                }
            )

    # TODO refactor move this code to separate function
    # execute api call for all missing datetime ranges
    weather_api_call_responses_processed = []
    for weather_api_call in weather_api_calls:
        delta = weather_api_call["end"] - weather_api_call["start"]
        if delta.days > WEATHER_API_CALL_DAYS_LIMIT:
            # TODO split into several api_calls
            raise (
                ValueError(
                    f"Above limit of {WEATHER_API_CALL_DAYS_LIMIT} days between start and end date for surfspot weather data."
                )
            )

        dt_start = arrow.get(weather_api_call["start"])
        dt_end = arrow.get(weather_api_call["end"])
        response = requests.get(
            "https://api.stormglass.io/v2/weather/point",
            params={
                "lat": weather_api_call["lat"],
                "lng": weather_api_call["lng"],
                # https://docs.stormglass.io/#/weather?id=point-request
                "params": ",".join(
                    [
                        "waterTemperature",
                        "wavePeriod",
                        "waveDirection",
                        "waveHeight",
                        "windWaveDirection",
                        "windWaveHeight",
                        "windWavePeriod",
                        "swellPeriod",
                        "secondarySwellPeriod",
                        "swellDirection",
                        "secondarySwellDirection",
                        "swellHeight",
                        "secondarySwellHeight",
                        "windSpeed",
                        "windSpeed20m",
                        "windSpeed30m",
                        "windSpeed40m",
                        "windSpeed50m",
                        "windSpeed80m",
                        "windSpeed100m",
                        "windSpeed1000hpa",
                        "windSpeed800hpa",
                        "windSpeed500hpa",
                        "windSpeed200hpa",
                        "windDirection",
                        "windDirection20m",
                        "windDirection30m",
                        "windDirection40m",
                        "windDirection50m",
                        "windDirection80m",
                        "windDirection100m",
                        "windDirection1000hpa",
                        "windDirection800hpa",
                        "windDirection500hpa",
                        "windDirection200hpa",
                        "airTemperature",
                        "airTemperature80m",
                        "airTemperature100m",
                        "airTemperature1000hpa",
                        "airTemperature800hpa",
                        "airTemperature500hpa",
                        "airTemperature200hpa",
                        "precipitation",
                        "gust",
                        "cloudCover",
                        "humidity",
                        "pressure",
                        "visibility",
                        "currentSpeed",
                        "currentDirection",
                        "iceCover",
                        "snowDepth",
                        "seaLevel",
                    ]
                ),
                "start": dt_start.to("UTC").timestamp(),  # Convert to UTC timestamp
                "end": dt_end.to("UTC").timestamp(),
                # "end": weather_api_call["start"].shift(days=WEATHER_API_CALL_DAYS_LIMIT).to("UTC").timestamp(),
            },
            headers={"Authorization": os.getenv("STORMGLASS_API_KEY")},
            timeout=10,
        )
        res_dict = response.json()
        # process response
        # separate content based on source
        weather_data_response = {}
        if "errors" in res_dict and res_dict["errors"]:
            raise (Exception(str(res_dict["errors"])))

        for hour in res_dict["hours"]:
            if "time" not in hour:
                continue
            time = hour["time"]
            weather_data_response[time] = {}
            for api_key, var_name in WeatherData.API_CALL_MAP.items():
                if isinstance(hour[api_key], dict):
                    res_var_value_dict = hour[api_key]
                    for source, var_value in res_var_value_dict.items():
                        # create key tree if source not yet in weather_data_response
                        if source in weather_data_response[time]:
                            weather_data_response[time][source][var_name] = var_value
                        else:
                            weather_data_response[time][source] = {var_name: var_value}

        # save WeatherData to db and attach to SurfSession
        weather_data_model_dicts = []
        for time, res in weather_data_response.items():
            if isinstance(res, dict):
                for source, weather_data_dict in res.items():
                    # add required fields for WeatherData db model
                    weather_data_dict["datetime"] = time
                    weather_data_dict["source"] = source
                    weather_data_dict["surfspot"] = weather_api_call["surfspot_id"]

                    weather_data_model_dicts.append(weather_data_dict)

        for weather_data_model_dict in weather_data_model_dicts:
            source_db_model_ = Source(name=source).__dict__
            source_db_model_.pop("_state")

            weather_data_model_dict["source"], _ = Source.objects.get_or_create(
                source_db_model_
            )
            weather_data_model_dict["surfspot"] = SurfSpot.objects.get(
                pk=weather_data_model_dict["surfspot"]
            )

            # weather_data_exists = WeatherData.objects.filter(
            #     surfspot__id=weather_data_model_dict["surfspot"].id,
            #     source__id=weather_data_model_dict["source"].id,
            #     datetime=weather_data_model_dict["datetime"],
            # ).exists()

            db_model_obj = WeatherData(**weather_data_model_dict)
            db_model_obj.save()

            # if not weather_data_exists:
            #     db_model_obj = WeatherData(**weather_data_model_dict)
            #     db_model_obj.save()
            weather_api_call_responses_processed.append(weather_data_model_dict)

    # prepare surf_sessions_weather_attached to contain surf_spot fields including weather data for hourly datetime range
    # TODO TODO TODO TODO TODO

    return surf_sessions_weather_attached


@login_required
def analyze_surf_sessions(request):
    """Let the user select surf session for analytics."""
    # TODO consider renaming: select surf session and than another view to display analysis for specific surf session
    template_name = "analyze_surf_sessions.html"

    surf_sessions = SurfSession.objects.filter(user=request.user)
    # TODO fix too many surf sessions for user (consider select or adjust user flow)
    # TODO attach weather data to surf sessions (+ trigger forecast retrieval if not available)
    surf_sessions_weather_attached = attach_weather_to_surf_sessions(surf_sessions)

    context = {"surf_sessions": surf_sessions_weather_attached}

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
