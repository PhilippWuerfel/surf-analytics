from django.urls import path

from . import views

app_name = "surf"

urlpatterns = [
    path("", views.home, name="home"),
    path("spots/", views.spot_list, name="spot_list"),
    path("spots/create/", views.spot_create, name="spot_create"),
    path("spots/map/", views.spot_map, name="spot_map"),
    path("spots/<int:spot_id>/", views.spot_detail, name="spot_detail"),
    path("spots/<int:spot_id>/delete/", views.spot_delete, name="spot_delete"),
    path("sessions/", views.session_list, name="session_list"),
    path("sessions/<int:session_id>/", views.session_detail, name="session_detail"),
    path("sessions/<int:session_id>/edit/", views.session_edit, name="session_edit"),
    path(
        "sessions/<int:session_id>/delete/", views.session_delete, name="session_delete"
    ),
    path(
        "sessions/bulk-delete/", views.session_bulk_delete, name="session_bulk_delete"
    ),
    path("upload/", views.csv_upload, name="csv_upload"),
    path("spots/<int:spot_id>/upload/", views.spot_csv_upload, name="spot_csv_upload"),
    path(
        "api/spots/<int:spot_id>/weather/",
        views.spot_weather_api,
        name="spot_weather_api",
    ),
]
