from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils.translation import gettext_lazy as _

from .managers import CustomUserManager


class CustomUser(AbstractUser):
    """Custom user model with email authentication and surf persona preferences."""

    username = None
    email = models.EmailField(_("email address"), unique=True)

    # Persona selection
    EXPERIENCE_CHOICES = [
        ("basic", "Basic Surfer"),
        ("advanced", "Advanced Surfer"),
    ]
    experience_level = models.CharField(
        max_length=20,
        choices=EXPERIENCE_CHOICES,
        default="basic",
        help_text=_("Experience level determines interface complexity"),
    )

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

    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email

    @property
    def is_basic_user(self):
        """Check if user prefers basic interface."""
        return self.experience_level == "basic"

    @property
    def is_advanced_user(self):
        """Check if user prefers advanced interface."""
        return self.experience_level == "advanced"
