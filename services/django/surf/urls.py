"""
surf/urls.py
"""

from django.urls import path

from . import views

urlpatterns = [
    path("post/surfspot", views.add_surf_spot, name="add_surf_spot"),
    path(
        "post/surfsession",
        views.upload_surf_session_and_ride,
        name="upload_surf_session_and_ride",
    ),
    path(
        "upload/surfsession",
        views.upload_surfsession_csv,
        name="upload_surfsession_csv",
    ),
]
