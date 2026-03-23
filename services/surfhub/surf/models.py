from django.contrib.auth import get_user_model
from django.db import models
from django_countries.fields import CountryField

User = get_user_model()

WAVE_SIZE_CHOICES = [
    ("knee-waist", "Knee to Waist"),
    ("waist-chest", "Waist to Chest"),
    ("chest-head", "Chest to Head"),
    ("overhead", "Overhead"),
    ("well-overhead", "Well Overhead"),
]

STAR_RATING_CHOICES = [
    (1, "1 Star"),
    (2, "2 Stars"),
    (3, "3 Stars"),
    (4, "4 Stars"),
    (5, "5 Stars"),
]

TIDE_CHOICES = [
    ("low", "Low Tide"),
    ("low-mid", "Low to Mid Tide"),
    ("mid", "Mid Tide"),
    ("mid-high", "Mid to High Tide"),
    ("high", "High Tide"),
    ("any", "Any Tide"),
]

VISIBILITY_CHOICES = [
    ("private", "Private"),
    ("public", "Public"),
]


class SurfSpot(models.Model):
    """Model to describe surf spots."""

    # Core fields
    name = models.CharField(max_length=200)
    latitude = models.DecimalField(max_digits=9, decimal_places=6)
    longitude = models.DecimalField(max_digits=9, decimal_places=6)
    description = models.TextField(blank=True)
    region = models.CharField(
        max_length=100,
        blank=True,
        help_text="Region or province (e.g., Landes, Cantabria, Basque Country)",
    )
    country = CountryField(null=True, blank=True)

    # Surf characteristics
    break_type = models.CharField(
        max_length=20,
        choices=[
            ("beach", "Beach Break"),
            ("point", "Point Break"),
            ("reef", "Reef Break"),
        ],
        blank=True,
    )

    # Visibility
    visibility = models.CharField(
        max_length=10, choices=VISIBILITY_CHOICES, default="private"
    )

    # Forecast tracking
    last_forecast_update = models.DateTimeField(
        null=True,
        blank=True,
        help_text="When forecast data was last successfully fetched for this spot",
    )

    # Metadata
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["name", "latitude", "longitude"],
                name="unique_spot_name_location",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.country.name if self.country else 'N/A'})"


class UserSurfSpotPreferences(models.Model):
    """Per-user condition preferences for a surf spot."""

    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="spot_preferences"
    )
    spot = models.ForeignKey(
        SurfSpot, on_delete=models.CASCADE, related_name="user_preferences"
    )

    @classmethod
    def for_user_spot(cls, user, spot):
        """Get or create preferences for a user-spot pair."""
        prefs, _ = cls.objects.get_or_create(user=user, spot=spot)
        return prefs

    # Sea level preferences (meters)
    best_sea_level_min = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    best_sea_level_max = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    best_sea_level_any = models.BooleanField(default=False)

    best_tide = models.CharField(
        choices=TIDE_CHOICES, max_length=10, null=True, blank=True
    )

    # Swell preferences (degrees and meters)
    best_swell_direction_min = models.FloatField(
        null=True,
        blank=True,
        help_text="Minimum optimal swell direction in degrees (0-360)",
    )
    best_swell_direction_max = models.FloatField(
        null=True,
        blank=True,
        help_text="Maximum optimal swell direction in degrees (0-360)",
    )
    best_swell_size_min = models.FloatField(
        null=True, blank=True, help_text="Minimum optimal swell size in meters"
    )
    best_swell_size_max = models.FloatField(
        null=True, blank=True, help_text="Maximum optimal swell size in meters"
    )
    best_swell_wave_period_min = models.FloatField(
        null=True,
        blank=True,
        help_text="Minimum optimal swell wave period in seconds",
    )
    best_swell_wave_period_max = models.FloatField(
        null=True,
        blank=True,
        help_text="Maximum optimal swell wave period in seconds",
    )

    # Favorite
    is_favorite = models.BooleanField(default=False)

    # Personal notes
    notes = models.TextField(blank=True, default="")

    # Wind preferences (degrees and km/h)
    best_wind_direction_min = models.FloatField(
        null=True,
        blank=True,
        help_text="Minimum optimal wind direction in degrees (0-360)",
    )
    best_wind_direction_max = models.FloatField(
        null=True,
        blank=True,
        help_text="Maximum optimal wind direction in degrees (0-360)",
    )
    best_wind_speed_min = models.FloatField(
        null=True, blank=True, help_text="Minimum optimal wind speed in km/h"
    )
    best_wind_speed_max = models.FloatField(
        null=True, blank=True, help_text="Maximum optimal wind speed in km/h"
    )

    # Auto-derivation flags
    auto_derive_preferences = models.BooleanField(default=True)
    auto_derive_weights = models.BooleanField(default=True)

    # Scoring dimension weights (stored as 0-100 percentages, normalized in scoring.py)
    weight_swell_direction = models.FloatField(default=11)
    weight_swell_size = models.FloatField(default=23)
    weight_swell_period = models.FloatField(default=7)
    weight_wind_direction = models.FloatField(default=27)
    weight_wind_speed = models.FloatField(default=23)
    weight_tide = models.FloatField(default=9)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "spot"],
                name="unique_user_spot_preferences",
            ),
        ]

    def __str__(self):
        return f"{self.user.email} prefs for {self.spot.name}"

    @classmethod
    def get_units(cls, unit_system: str = "metric") -> dict:
        """Return a dictionary of field names and their corresponding units."""
        from surfhub.units import get_unit_label, get_unit_type

        return {
            f.name: get_unit_label(f.name, unit_system)
            for f in cls._meta.fields
            if isinstance(f, models.FloatField | models.DecimalField)
            and get_unit_type(f.name)
        }

    def get_as_imperial(self):
        """Return a dictionary of field names and their corresponding values in imperial units."""
        from surfhub.units import convert_value, get_unit_type

        data = {}
        for field in self._meta.fields:
            value = getattr(self, field.name)
            if get_unit_type(field.name) and value is not None:
                data[field.name] = convert_value(value, field.name)
            else:
                data[field.name] = value
        return data

    def _is_in_range(self, value, min_attr, max_attr, circular=False):
        min_val = getattr(self, min_attr)
        max_val = getattr(self, max_attr)
        if min_val is None or max_val is None:
            return None
        if circular and min_val > max_val:
            return value >= min_val or value <= max_val
        return min_val <= value <= max_val

    def is_swell_direction_in_range(self, direction):
        """Check if swell direction falls within optimal range."""
        return self._is_in_range(
            direction,
            "best_swell_direction_min",
            "best_swell_direction_max",
            circular=True,
        )

    def is_wind_direction_in_range(self, direction):
        """Check if wind direction falls within optimal range."""
        return self._is_in_range(
            direction,
            "best_wind_direction_min",
            "best_wind_direction_max",
            circular=True,
        )

    def is_swell_size_in_range(self, size):
        """Check if swell size falls within optimal range."""
        return self._is_in_range(size, "best_swell_size_min", "best_swell_size_max")

    def is_wind_speed_in_range(self, speed):
        """Check if wind speed falls within optimal range."""
        return self._is_in_range(speed, "best_wind_speed_min", "best_wind_speed_max")

    def is_swell_wave_period_in_range(self, period):
        """Check if swell wave period falls within optimal range."""
        return self._is_in_range(
            period, "best_swell_wave_period_min", "best_swell_wave_period_max"
        )

    @property
    def best_tide_phase_min(self):
        """Lower bound of tide phase range for the selected best_tide category."""
        from surf.services.scoring import TIDE_PHASE_RANGES

        r = TIDE_PHASE_RANGES.get(self.best_tide)
        return r[0] if r else None

    @property
    def best_tide_phase_max(self):
        """Upper bound of tide phase range for the selected best_tide category."""
        from surf.services.scoring import TIDE_PHASE_RANGES

        r = TIDE_PHASE_RANGES.get(self.best_tide)
        return r[1] if r else None


class SurfLogBase(models.Model):
    """Abstract base for surf log entries (sessions and spot checks)."""

    datetime = models.DateTimeField()
    crowd_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES,
        null=True,
        blank=True,
        help_text="How many people were in the water?",
    )
    surf_condition_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES,
        null=True,
        blank=True,
        help_text="How good were the surf conditions?",
    )
    wave_size = models.CharField(
        max_length=20,
        choices=WAVE_SIZE_CHOICES,
        blank=True,
        help_text="Estimated wave size",
    )
    comment = models.CharField(max_length=500, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-datetime"]


class SurfSession(SurfLogBase):
    """Surf session with performance metrics from Garmin/smartwatch data."""

    # Core FKs (not in base to preserve existing related_name values)
    surfspot = models.ForeignKey(
        SurfSpot, on_delete=models.CASCADE, related_name="sessions"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="surf_sessions"
    )

    # Session-specific rating
    personal_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES,
        null=True,
        blank=True,
        help_text="How was your personal session?",
    )

    # Garmin/Smartwatch data fields
    favorite = models.BooleanField(default=False, null=True, blank=True)
    title = models.CharField(max_length=100, null=True, blank=True)
    distance = models.FloatField(
        null=True, blank=True, help_text="Total distance in meters"
    )
    session_time = models.DurationField(
        null=True, blank=True, help_text="Total duration of the session"
    )
    avg_speed = models.FloatField(
        null=True, blank=True, help_text="Average speed in m/s"
    )
    max_speed = models.FloatField(
        null=True, blank=True, help_text="Maximum speed in m/s"
    )
    total_waves = models.IntegerField(null=True, blank=True)
    longest_wave = models.FloatField(
        null=True, blank=True, help_text="Longest wave in meters"
    )
    surf_time = models.DurationField(
        null=True, blank=True, help_text="Time actually surfing"
    )
    surf_distance = models.FloatField(
        null=True, blank=True, help_text="Distance surfing waves"
    )
    avg_surf_speed = models.FloatField(
        null=True, blank=True, help_text="Average surfing speed"
    )
    moving_time = models.DurationField(null=True, blank=True)
    elapsed_time = models.DurationField(
        null=True, blank=True, help_text="Total duration of the session (inlc. breaks)"
    )

    class Meta:
        ordering = ["-datetime"]
        constraints = [
            models.UniqueConstraint(
                fields=["surfspot", "datetime", "user"],
                name="unique_session_per_spot_time_user",
            ),
        ]

    def __str__(self):
        return f"{self.user.email} - {self.surfspot.name} ({self.datetime.date()})"


class SurfSpotCheck(SurfLogBase):
    """Quick spot observation without surfing."""

    surfspot = models.ForeignKey(
        SurfSpot, on_delete=models.CASCADE, related_name="checks"
    )
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="spot_checks")

    class Meta:
        ordering = ["-datetime"]
        constraints = [
            models.UniqueConstraint(
                fields=["surfspot", "datetime", "user"],
                name="unique_check_per_spot_time_user",
            ),
        ]

    def __str__(self):
        return (
            f"Check: {self.user.email} - {self.surfspot.name} ({self.datetime.date()})"
        )


class SurfSpotSessionStats(models.Model):
    """Aggregated condition statistics calculated from user sessions at a spot.

    Stores both average ranges (mean of per-session min/max) and true ranges
    (global min/max across all sessions) for swell and wind conditions.
    """

    spot = models.ForeignKey(
        SurfSpot, on_delete=models.CASCADE, related_name="session_stats_set"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="spot_session_stats"
    )

    # Swell Direction (degrees)
    swell_direction_avg_min = models.FloatField(null=True, blank=True)
    swell_direction_avg_max = models.FloatField(null=True, blank=True)
    swell_direction_true_min = models.FloatField(null=True, blank=True)
    swell_direction_true_max = models.FloatField(null=True, blank=True)

    # Swell Size (meters)
    swell_size_avg_min = models.FloatField(null=True, blank=True)
    swell_size_avg_max = models.FloatField(null=True, blank=True)
    swell_size_true_min = models.FloatField(null=True, blank=True)
    swell_size_true_max = models.FloatField(null=True, blank=True)

    # Swell Wave Period (seconds)
    swell_wave_period_avg_min = models.FloatField(null=True, blank=True)
    swell_wave_period_avg_max = models.FloatField(null=True, blank=True)
    swell_wave_period_true_min = models.FloatField(null=True, blank=True)
    swell_wave_period_true_max = models.FloatField(null=True, blank=True)

    # Wind Direction (degrees)
    wind_direction_avg_min = models.FloatField(null=True, blank=True)
    wind_direction_avg_max = models.FloatField(null=True, blank=True)
    wind_direction_true_min = models.FloatField(null=True, blank=True)
    wind_direction_true_max = models.FloatField(null=True, blank=True)

    # Wind Speed (km/h)
    wind_speed_avg_min = models.FloatField(null=True, blank=True)
    wind_speed_avg_max = models.FloatField(null=True, blank=True)
    wind_speed_true_min = models.FloatField(null=True, blank=True)
    wind_speed_true_max = models.FloatField(null=True, blank=True)

    # Meta
    sessions_count = models.PositiveIntegerField(default=0)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["spot", "user"],
                name="unique_spot_user_session_stats",
            ),
        ]

    def __str__(self):
        return f"Session Stats: {self.spot.name} ({self.user.email})"
