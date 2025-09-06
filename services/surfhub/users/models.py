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

    created_at = models.DateTimeField(auto_now_add=True, null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True, null=True, blank=True)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = []

    objects = CustomUserManager()

    def __str__(self):
        return self.email
