# views.py
import csv

from django.shortcuts import redirect, render

from .forms import SurfRideForm, SurfSessionCsvForm, SurfSessionForm, SurfSpotForm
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


def upload_surf_session_and_ride(request):
    if request.method == "POST":
        session_form = SurfSessionForm(request.POST)
        ride_form = SurfRideForm(request.POST)

        if session_form.is_valid() and ride_form.is_valid():
            session = session_form.save()
            ride = ride_form.save(commit=False)
            ride.surfsession = session
            ride.save()
            return redirect("success_page")  # Redirect to a success page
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


def upload_surfsession_csv(request):
    if request.method == "POST":
        form = SurfSessionCsvForm(request.POST, request.FILES)
        if form.is_valid():
            # Process the uploaded CSV file
            uploaded_file = request.FILES["csv_file"]

            # Ensure the uploaded file is a CSV
            if not uploaded_file.name.endswith(".csv"):
                return render(
                    request,
                    "upload_surfsession_csv.html",
                    {"form": form, "error_message": "Please upload a CSV file."},
                )

            # Process the CSV file and create SurfSession objects
            csv_data = csv.DictReader(uploaded_file.read().decode("utf-8").splitlines())
            for row in csv_data:
                # Map CSV columns to SurfSession model fields
                surf_session = SurfSession(
                    surfspot=row["Surf Spot"],
                    datetime=row["Date"],
                    favorite=row["Favorite"],
                    title=row["Title"],
                    distance=row["Distance"],
                    calories=row["Calories"],
                    session_time=row["Session Time"],
                    avg_hr=row["Avg HR"],
                    max_hr=row["Max HR"],
                    aerobic_te=row["Aerobic TE"],
                    avg_speed=row["Avg Speed"],
                    max_speed=row["Max Speed"],
                    training_stress_score=row["Training Stress Score®"],
                    total_waves=row["Total Waves"],
                    longest_wave=row["Longest Wave"],
                    max_speed_surf_time=row["Max Speed"],
                    surf_distance=row["Surf Time"],
                    avg_surf_speed=row["Total Surf Distance"],
                    moving_time=row["Avg Surf Speed"],
                    elapsed_time=row["Moving Time"],
                )
                surf_session.save()

            # return redirect('/success_page')  # TODO Redirect to a success page
            render(request, "success_page.html")
    else:
        form = SurfSessionCsvForm()

    return render(request, "upload_surfsession_csv.html", {"form": form})
