from django.urls import path

from . import views

app_name = "surf"

urlpatterns = [
    path("", views.home, name="home"),
    path("spots/", views.spot_list, name="spot_list"),
    path("spots/create/", views.spot_create, name="spot_create"),
    path("spots/<int:spot_id>/", views.spot_detail, name="spot_detail"),
    path("spots/<int:spot_id>/edit/", views.spot_edit, name="spot_edit"),
    path(
        "spots/<int:spot_id>/forecast/day/<str:day_date>/",
        views.spot_forecast_day,
        name="spot_forecast_day",
    ),
    path(
        "spots/<int:spot_id>/tab/insights/",
        views.spot_tab_insights,
        name="spot_tab_insights",
    ),
    path(
        "spots/<int:spot_id>/tab/log/",
        views.spot_tab_log,
        name="spot_tab_log",
    ),
    path("spots/<int:spot_id>/delete/", views.spot_delete, name="spot_delete"),
    path("sessions/", views.session_list, name="session_list"),
    path("sessions/<int:session_id>/", views.session_detail, name="session_detail"),
    path(
        "spots/<int:spot_id>/sessions/create/",
        views.session_create,
        name="session_create",
    ),
    path("sessions/<int:session_id>/edit/", views.session_edit, name="session_edit"),
    path(
        "sessions/<int:session_id>/delete/", views.session_delete, name="session_delete"
    ),
    path(
        "sessions/bulk-delete/", views.session_bulk_delete, name="session_bulk_delete"
    ),
    path("spots/<int:spot_id>/upload/", views.spot_csv_upload, name="spot_csv_upload"),
    path(
        "spots/<int:spot_id>/preferences/",
        views.spot_preferences_edit,
        name="spot_preferences_edit",
    ),
    path(
        "spots/<int:spot_id>/preferences/partial/",
        views.spot_preferences_partial,
        name="spot_preferences_partial",
    ),
    path(
        "spots/<int:spot_id>/preferences/save/",
        views.spot_preferences_save,
        name="spot_preferences_save",
    ),
    path(
        "spots/<int:spot_id>/notes/save/",
        views.spot_notes_save,
        name="spot_notes_save",
    ),
    path(
        "spots/<int:spot_id>/favorite/toggle/",
        views.spot_favorite_toggle,
        name="spot_favorite_toggle",
    ),
    path(
        "spots/<int:spot_id>/preferences/suggest/",
        views.spot_preferences_suggest,
        name="spot_preferences_suggest",
    ),
    # Per-spot log pagination (HTMX)
    path(
        "spots/<int:spot_id>/log/sessions/",
        views.spot_log_sessions,
        name="spot_log_sessions",
    ),
    path(
        "spots/<int:spot_id>/log/checks/",
        views.spot_log_checks,
        name="spot_log_checks",
    ),
    # Spot checks
    path("checks/", views.check_list, name="check_list"),
    path(
        "spots/<int:spot_id>/checks/create/",
        views.check_create,
        name="check_create",
    ),
    path("checks/<int:check_id>/", views.check_detail, name="check_detail"),
    path("checks/<int:check_id>/edit/", views.check_edit, name="check_edit"),
    path("checks/<int:check_id>/delete/", views.check_delete, name="check_delete"),
    path(
        "checks/<int:check_id>/convert/",
        views.convert_check_to_session,
        name="convert_check_to_session",
    ),
    path("plan/", views.plan, name="plan"),
    path("map/", views.spot_map, name="spot_map"),
]
