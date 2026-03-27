from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

from .managers import CustomUserManager


class CustomUser(AbstractUser):
    """Custom user model with email authentication and surf persona preferences."""

    username = None
    email = models.EmailField(_("email address"), unique=True)

    # Units preference
    UNITS_CHOICES = [
        ("metric", "Metric (m, km/h, °C)"),
        ("imperial", "Imperial (ft, mph, °F)"),
    ]
    preferred_units = models.CharField(
        max_length=10,
        choices=UNITS_CHOICES,
        default="metric",
        help_text=_("Preferred units for measurements"),
    )

    WIND_SPEED_UNIT_CHOICES = [
        ("", "System default"),
        ("kmh", "km/h"),
        ("mph", "mph"),
        ("ms", "m/s"),
        ("knots", "knots"),
    ]
    preferred_wind_speed_unit = models.CharField(
        max_length=10,
        choices=WIND_SPEED_UNIT_CHOICES,
        default="",
        blank=True,
        help_text=_("Preferred unit for wind speed and gust display"),
    )

    # Email verification
    email_verified = models.BooleanField(
        default=False,
        help_text=_("Designates whether this user has verified their email address."),
    )
    email_verification_token = models.CharField(
        max_length=64,
        blank=True,
        null=True,
        help_text=_("Token for email verification"),
    )

    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email

    def generate_email_verification_token(self):
        """Generate a new email verification token."""
        import secrets

        self.email_verification_token = secrets.token_urlsafe(32)
        return self.email_verification_token

    def is_email_verified(self):
        """Check if user's email is verified."""
        return self.email_verified
