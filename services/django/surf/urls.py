"""
surf/urls.py
"""

from django.urls import path

from . import views

urlpatterns = [
    path("post/surfspot", views.add_surf_spot, name="add_surf_spot"),
    path(
        "upload/surfsessions",
        views.upload_surf_sessions_csv,
        name="upload_surf_sessions_csv",
    ),
    path(
        "post/surfsessions",
        views.add_surf_sessions,
        name="add_surf_sessions",
    ),
    path(
        "get/surfsessions/analytics",
        views.analyze_surf_sessions,
        name="analyze_surf_sessions",
    ),
    path(
        "get/surfsessions/forecast",
        views.forecast_surf_sessions,
        name="forecast_surf_sessions",
    ),
]
