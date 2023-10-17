"""
home/urls.py
"""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.surf_home, name="home"),
]
