"""users - user system URL Configuration."""

from django.urls import include, path

from . import views

app_name = "users"

urlpatterns = [
    # Add implementations of django contrib for authentication (accounts, login, logout, password management)
    path("", include("django.contrib.auth.urls")),
    # Add subpath to account/ for SignUp
    path("signup/", views.signup, name="signup"),
    # user functions urls
    path("settings/", views.user_settings, name="settings"),
    # Email verification URLs
    path("verify-email/<str:token>/", views.verify_email, name="verify_email"),
    path(
        "resend-verification/",
        views.resend_verification_email,
        name="resend_verification",
    ),
]
