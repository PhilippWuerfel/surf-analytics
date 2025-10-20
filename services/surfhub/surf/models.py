from django.contrib.auth import get_user_model
from django.db import models
from django_countries.fields import CountryField

User = get_user_model()

STAR_RATING_CHOICES = [
    (1, "1 Star"),
    (2, "2 Stars"),
    (3, "3 Stars"),
    (4, "4 Stars"),
    (5, "5 Stars"),
]


class SurfSpot(models.Model):
    """Model to describe surf spots."""

    # Core fields
    name = models.CharField(max_length=200)
    latitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
    longitude = models.DecimalField(
        max_digits=9, decimal_places=6, null=True, blank=True
    )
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

    # Sea level preferences (precise ranges in meters)
    best_sea_level_min = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    best_sea_level_max = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    best_sea_level_any = models.BooleanField(
        default=False
    )  # True = works at all sea levels

    best_tide = models.CharField(
        choices=[
            ("low", "Low Tide"),
            ("low-mid", "Low to Mid Tide"),
            ("mid", "Mid Tide"),
            ("mid-high", "Mid to High Tide"),
            ("high", "High Tide"),
            ("any", "Any Tide"),
        ],
        max_length=10,
        null=True,
        blank=True,
    )

    # Swell preferences (ranges in meters and degrees)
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

    # Wind preferences (ranges in km/h and degrees)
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

    # Session-based metrics (calculated from historical sessions)
    session_swell_direction_min_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average minimum swell direction from sessions (degrees)",
    )
    session_swell_direction_max_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average maximum swell direction from sessions (degrees)",
    )
    session_swell_size_min_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average minimum swell size from sessions (meters)",
    )
    session_swell_size_max_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average maximum swell size from sessions (meters)",
    )
    session_wind_direction_min_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average minimum wind direction from sessions (degrees)",
    )
    session_wind_direction_max_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average maximum wind direction from sessions (degrees)",
    )
    session_wind_speed_min_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average minimum wind speed from sessions (km/h)",
    )
    session_wind_speed_max_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average maximum wind speed from sessions (km/h)",
    )
    session_swell_wave_period_min_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average minimum swell wave period from sessions (seconds)",
    )
    session_swell_wave_period_max_avg = models.FloatField(
        null=True,
        blank=True,
        help_text="Average maximum swell wave period from sessions (seconds)",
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
                fields=["name", "created_by"], name="unique_spot_name_per_user"
            ),
            models.UniqueConstraint(
                fields=["latitude", "longitude", "created_by"],
                name="unique_coordinates_per_user",
            ),
        ]

    def __str__(self):
        return f"{self.name} ({self.country.name if self.country else 'N/A'})"

    @classmethod
    def get_units(cls, unit_system: str = "metric") -> dict:
        """Return a dictionary of field names and their corresponding units."""
        if unit_system == "imperial":
            return {
                "best_sea_level_min": "ft",
                "best_sea_level_max": "ft",
                "best_swell_size_min": "ft",
                "best_swell_size_max": "ft",
                "best_swell_direction_min": "°",
                "best_swell_direction_max": "°",
                "best_wind_speed_min": "mph",
                "best_wind_speed_max": "mph",
                "best_wind_direction_min": "°",
                "best_wind_direction_max": "°",
                "session_swell_size_min_avg": "ft",
                "session_swell_size_max_avg": "ft",
                "session_swell_direction_min_avg": "°",
                "session_swell_direction_max_avg": "°",
                "session_wind_speed_min_avg": "mph",
                "session_wind_speed_max_avg": "mph",
                "session_wind_direction_min_avg": "°",
                "session_wind_direction_max_avg": "°",
                "session_swell_wave_period_min_avg": "s",
                "session_swell_wave_period_max_avg": "s",
            }
        else:
            return {
                "best_sea_level_min": "m",
                "best_sea_level_max": "m",
                "best_swell_size_min": "m",
                "best_swell_size_max": "m",
                "best_swell_direction_min": "°",
                "best_swell_direction_max": "°",
                "best_wind_speed_min": "km/h",
                "best_wind_speed_max": "km/h",
                "best_wind_direction_min": "°",
                "best_wind_direction_max": "°",
                "session_swell_size_min_avg": "m",
                "session_swell_size_max_avg": "m",
                "session_swell_direction_min_avg": "°",
                "session_swell_direction_max_avg": "°",
                "session_wind_speed_min_avg": "km/h",
                "session_wind_speed_max_avg": "km/h",
                "session_wind_direction_min_avg": "°",
                "session_wind_direction_max_avg": "°",
                "session_swell_wave_period_min_avg": "s",
                "session_swell_wave_period_max_avg": "s",
            }

    def get_as_imperial(self):
        """Return a dictionary of field names and their corresponding values in imperial units."""
        units = self.get_units(unit_system="imperial")
        data = {}
        for field in self._meta.fields:
            field_name = field.name
            if field_name in units:
                value = getattr(self, field_name)
                if value is not None:
                    if "sea_level" in field_name or "swell_size" in field_name:
                        # Convert meters to feet
                        data[field_name] = value * 3.28084
                    elif "wind_speed" in field_name:
                        # Convert km/h to mph
                        data[field_name] = value * 0.621371
                    else:
                        # Directions remain in degrees
                        data[field_name] = value
                else:
                    data[field_name] = value
            else:
                data[field_name] = getattr(self, field_name)
        return data

    def is_swell_direction_in_range(self, direction):
        """Check if a swell direction (in degrees) falls within the optimal range."""
        if not self.best_swell_direction_min or not self.best_swell_direction_max:
            return None  # No range defined

        min_dir = self.best_swell_direction_min
        max_dir = self.best_swell_direction_max

        if min_dir <= max_dir:
            # Normal range (e.g., 90° to 180°)
            return min_dir <= direction <= max_dir
        else:
            # Wraparound range (e.g., 315° to 45°)
            return direction >= min_dir or direction <= max_dir

    def is_wind_direction_in_range(self, direction):
        """Check if a wind direction (in degrees) falls within the optimal range."""
        if not self.best_wind_direction_min or not self.best_wind_direction_max:
            return None  # No range defined

        min_dir = self.best_wind_direction_min
        max_dir = self.best_wind_direction_max

        if min_dir <= max_dir:
            # Normal range (e.g., 90° to 180°)
            return min_dir <= direction <= max_dir
        else:
            # Wraparound range (e.g., 315° to 45°)
            return direction >= min_dir or direction <= max_dir

    def is_swell_size_in_range(self, size):
        """Check if a swell size (in meters) falls within the optimal range."""
        if not self.best_swell_size_min or not self.best_swell_size_max:
            return None  # No range defined

        return self.best_swell_size_min <= size <= self.best_swell_size_max

    def is_wind_speed_in_range(self, speed):
        """Check if a wind speed (in km/h) falls within the optimal range."""
        if not self.best_wind_speed_min or not self.best_wind_speed_max:
            return None  # No range defined

        return self.best_wind_speed_min <= speed <= self.best_wind_speed_max


class SurfSession(models.Model):
    """Model to describe surf sessions.

    Stores session-level data from Garmin activities including performance metrics,
    ratings, and condition context. Individual wave tracking was removed for MVP
    simplicity - all surf metrics are aggregated at the session level.
    """

    # Core fields
    surfspot = models.ForeignKey(
        SurfSpot, on_delete=models.CASCADE, related_name="sessions"
    )
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, related_name="surf_sessions"
    )
    datetime = models.DateTimeField()

    # Rating system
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
    personal_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES,
        null=True,
        blank=True,
        help_text="How was your personal session?",
    )
    comment = models.CharField(max_length=500, null=True, blank=True)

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

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-datetime"]
        unique_together = ["surfspot", "datetime", "user"]

    def __str__(self):
        return f"{self.user.email} - {self.surfspot.name} ({self.datetime.date()})"
