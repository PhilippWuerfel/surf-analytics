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
        "spots/<int:spot_id>/log/spot-checks/",
        views.spot_log_spot_checks,
        name="spot_log_spot_checks",
    ),
    # Spot checks
    path("spot-checks/", views.spot_check_list, name="spot_check_list"),
    path(
        "spots/<int:spot_id>/spot-checks/create/",
        views.spot_check_create,
        name="spot_check_create",
    ),
    path(
        "spot-checks/<int:spot_check_id>/",
        views.spot_check_detail,
        name="spot_check_detail",
    ),
    path(
        "spot-checks/<int:spot_check_id>/edit/",
        views.spot_check_edit,
        name="spot_check_edit",
    ),
    path(
        "spot-checks/<int:spot_check_id>/delete/",
        views.spot_check_delete,
        name="spot_check_delete",
    ),
    path(
        "spot-checks/<int:spot_check_id>/convert/",
        views.convert_spot_check_to_session,
        name="convert_spot_check_to_session",
    ),
    path("plan/", views.plan, name="plan"),
    path("plan/results/", views.plan_results, name="plan_results"),
    path("map/", views.spot_map, name="spot_map"),
]
