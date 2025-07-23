from django.contrib.auth import get_user_model
from django.db import models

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

    COUNTRY_CODE_CHOICES = [
        # ISO 3166-1 alpha-2 code
        ("ES", "Spain"),
        ("FR", "France"),
        ("PT", "Portugal"),
        ("US", "United States"),
        ("AU", "Australia"),
        ("BR", "Brazil"),
        ("CR", "Costa Rica"),
        ("ID", "Indonesia"),
        ("MX", "Mexico"),
        ("PE", "Peru"),
        # Add more as needed
    ]

    # Basic fields (all users)
    name = models.CharField(max_length=200, unique=True)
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
    country_code = models.CharField(
        choices=COUNTRY_CODE_CHOICES, max_length=2, null=True, blank=True
    )

    # Advanced fields (advanced users only)
    break_type = models.CharField(
        max_length=20,
        choices=[
            ("beach", "Beach Break"),
            ("point", "Point Break"),
            ("reef", "Reef Break"),
        ],
        blank=True,
    )

    # Tide/Sea Level preferences
    # For basic users - simple tide categories
    best_tide = models.CharField(
        max_length=20,
        choices=[
            ("low", "Low Tide"),
            ("mid", "Mid Tide"),
            ("high", "High Tide"),
            ("all", "All Tides"),
        ],
        blank=True,
    )

    # For advanced users - precise sea level ranges (meters)
    best_sea_level_min = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    best_sea_level_max = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    best_sea_level_any = models.BooleanField(
        default=False
    )  # True = works at all sea levels

    best_swell_direction = models.CharField(max_length=10, blank=True)
    best_swell_size = models.CharField(max_length=20, blank=True)

    # Metadata
    created_by = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ["latitude", "longitude"]

    def __str__(self):
        return f"{self.name} ({self.get_country_code_display() or 'Unknown'})"


class SurfSession(models.Model):
    """Model to describe surf sessions."""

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
    calories = models.IntegerField(null=True, blank=True)
    session_time = models.DurationField(null=True, blank=True)
    avg_hr = models.IntegerField(null=True, blank=True, help_text="Average heart rate")
    max_hr = models.IntegerField(null=True, blank=True, help_text="Maximum heart rate")
    aerobic_te = models.FloatField(
        null=True, blank=True, help_text="Aerobic Training Effect"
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
    elapsed_time = models.DurationField(null=True, blank=True)

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-datetime"]

    def __str__(self):
        return f"{self.user.email} - {self.surfspot.name} ({self.datetime.date()})"


class SurfRide(models.Model):
    """Model to describe details of each wave surfed in a surf session."""

    surfsession = models.ForeignKey(
        SurfSession, on_delete=models.CASCADE, related_name="rides"
    )
    wave_number = models.IntegerField(null=True, blank=True)
    time = models.DurationField(null=True, blank=True, help_text="Duration of the ride")
    distance = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        null=True,
        blank=True,
        help_text="Distance of the ride in meters",
    )
    max_speed = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Maximum speed during ride in m/s",
    )
    avg_speed = models.DecimalField(
        max_digits=4,
        decimal_places=1,
        null=True,
        blank=True,
        help_text="Average speed during ride in m/s",
    )

    class Meta:
        ordering = ["wave_number"]

    def __str__(self):
        return f"Ride {self.wave_number or self.id} - {self.surfsession}"
