from django.db import models

STAR_RATING_CHOICES = [
    (1, "1 Star"),
    (2, "2 Stars"),
    (3, "3 Stars"),
    (4, "4 Stars"),
    (5, "5 Stars"),
]


class SurfSpot(models.Model):
    "Model to describe surf spots."
    COUNTRY_CODE_CHOICES = [
        # ISO 3166-1 alpha-2 code
        # TODO add more locations!
        ("ES", "Spain"),
        ("FR", "France"),
        ("PT", "Portugal"),
    ]
    name = models.CharField(max_length=50, unique=True)
    latitude = models.DecimalField(max_digits=6, decimal_places=3)
    longitude = models.DecimalField(max_digits=6, decimal_places=3)
    country_code = models.CharField(
        choices=COUNTRY_CODE_CHOICES, max_length=2, null=True, blank=True
    )

    def __str__(self) -> str:
        return str(self.name)


class SurfSession(models.Model):
    "Model to describe surf sesions."
    surfspot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    datetime = models.DateTimeField(auto_now=False)
    # personal rating fields
    overall_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES, null=True, blank=True
    )
    crowd_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES, null=True, blank=True
    )  # how many people were in the water?
    vibe_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES, null=True, blank=True
    )  # how was the vibe in the water?
    surf_condition_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES, null=True, blank=True
    )  # did good were the surf conditions?
    surf_flow_rating = models.IntegerField(
        choices=STAR_RATING_CHOICES, null=True, blank=True
    )  # how was your surf flow || how connected were you?
    comment = models.CharField(max_length=500, null=True, blank=True)
    # garmin export related fields
    favorite = models.BooleanField(default=False, null=True, blank=True)
    title = models.CharField(max_length=100, null=True, blank=True)
    distance = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    calories = models.IntegerField(null=True, blank=True)
    session_time = models.DurationField(null=True, blank=True)
    avg_hr = models.IntegerField(null=True, blank=True)
    max_hr = models.IntegerField(null=True, blank=True)
    aerobic_te = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    avg_speed = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    max_speed = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    training_stress_score = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    total_waves = models.IntegerField(null=True, blank=True)
    longest_wave = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    max_speed_surf_time = models.DurationField(null=True, blank=True)
    surf_distance = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True
    )
    avg_surf_speed = models.DecimalField(
        max_digits=4, decimal_places=2, null=True, blank=True
    )
    moving_time = models.DurationField(null=True, blank=True)
    elapsed_time = models.DurationField(null=True, blank=True)


class SurfRide(models.Model):
    """Model to describe details to each wave surfed in a surf session."""

    surfsession = models.ForeignKey(SurfSession, on_delete=models.CASCADE)
    wave_number = models.IntegerField(null=True, blank=True)
    time = models.DurationField(null=True, blank=True)
    distance = models.DecimalField(
        max_digits=5, decimal_places=2, null=True, blank=True
    )
    max_speed = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )
    avg_speed = models.DecimalField(
        max_digits=4, decimal_places=1, null=True, blank=True
    )


class Source(models.Model):
    "Model used in WeatherData to distinguish between data sources from public providers."
    name = models.CharField(max_length=20)  # e.g., 'dwd', 'noaa', 'sg', 'meteo'

    def __str__(self) -> str:
        return str(self.name)


class WeatherData(models.Model):
    "Model to describe weather data based on time in relation to SurfSpot and Source model. Data is usually retrieved from public forecast api's."
    surfspot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    source = models.ForeignKey(Source, on_delete=models.CASCADE)
    datetime = models.DateTimeField(auto_now=False)
    # weather attributes
    air_temperature = models.FloatField(null=True, blank=True)
    air_temperature_1000hpa = models.FloatField(null=True, blank=True)
    air_temperature_100m = models.FloatField(null=True, blank=True)
    air_temperature_200hpa = models.FloatField(null=True, blank=True)
    air_temperature_500hpa = models.FloatField(null=True, blank=True)
    air_temperature_800hpa = models.FloatField(null=True, blank=True)
    air_temperature_80m = models.FloatField(null=True, blank=True)
    cloud_cover = models.FloatField(null=True, blank=True)
    current_direction = models.FloatField(null=True, blank=True)
    current_speed = models.FloatField(null=True, blank=True)
    gust = models.FloatField(null=True, blank=True)
    humidity = models.FloatField(null=True, blank=True)
    ice_cover = models.FloatField(null=True, blank=True)
    precipitation = models.FloatField(null=True, blank=True)
    pressure = models.FloatField(null=True, blank=True)
    sea_level = models.FloatField(null=True, blank=True)
    secondary_swell_direction = models.FloatField(null=True, blank=True)
    secondary_swell_height = models.FloatField(null=True, blank=True)
    secondary_swell_period = models.FloatField(null=True, blank=True)
    snow_depth = models.FloatField(null=True, blank=True)
    swell_direction = models.FloatField(null=True, blank=True)
    swell_height = models.FloatField(null=True, blank=True)
    swell_period = models.FloatField(null=True, blank=True)
    visibility = models.FloatField(null=True, blank=True)
    water_temperature = models.FloatField(null=True, blank=True)
    wave_direction = models.FloatField(null=True, blank=True)
    wave_height = models.FloatField(null=True, blank=True)
    wave_period = models.FloatField(null=True, blank=True)
    wind_direction = models.FloatField(null=True, blank=True)
    wind_direction_1000hpa = models.FloatField(null=True, blank=True)
    wind_direction_100m = models.FloatField(null=True, blank=True)
    wind_direction_200hpa = models.FloatField(null=True, blank=True)
    wind_direction_20m = models.FloatField(null=True, blank=True)
    wind_direction_30m = models.FloatField(null=True, blank=True)
    wind_direction_40m = models.FloatField(null=True, blank=True)
    wind_direction_500hpa = models.FloatField(null=True, blank=True)
    wind_direction_50m = models.FloatField(null=True, blank=True)
    wind_direction_800hpa = models.FloatField(null=True, blank=True)
    wind_direction_80m = models.FloatField(null=True, blank=True)
    wind_speed = models.FloatField(null=True, blank=True)
    wind_speed_1000hpa = models.FloatField(null=True, blank=True)
    wind_speed_100m = models.FloatField(null=True, blank=True)
    wind_speed_200hpa = models.FloatField(null=True, blank=True)
    wind_speed_20m = models.FloatField(null=True, blank=True)
    wind_speed_30m = models.FloatField(null=True, blank=True)
    wind_speed_40m = models.FloatField(null=True, blank=True)
    wind_speed_500hpa = models.FloatField(null=True, blank=True)
    wind_speed_50m = models.FloatField(null=True, blank=True)
    wind_speed_800hpa = models.FloatField(null=True, blank=True)
    wind_speed_80m = models.FloatField(null=True, blank=True)
    wind_wave_direction = models.FloatField(null=True, blank=True)
    wind_wave_height = models.FloatField(null=True, blank=True)
    wind_wave_period = models.FloatField(null=True, blank=True)
