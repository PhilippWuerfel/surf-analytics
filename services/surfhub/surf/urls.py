from django.urls import path

from . import views

app_name = "surf"

urlpatterns = [
    path("", views.spot_list, name="spot_list"),
    path("spots/<int:spot_id>/", views.spot_detail, name="spot_detail"),
    path("sessions/", views.session_list, name="session_list"),
    path("sessions/<int:session_id>/", views.session_detail, name="session_detail"),
    path("upload/", views.csv_upload, name="csv_upload"),
    path(
        "api/spots/<int:spot_id>/weather/",
        views.spot_weather_api,
        name="spot_weather_api",
    ),
]
