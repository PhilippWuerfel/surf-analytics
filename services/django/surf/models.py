from django.db import models


class SurfSpot(models.Model):
    "Model to describe surf spots."
    name = models.CharField(max_length=50, unique=True)
    latitude = models.FloatField()
    longitude = models.FloatField()


class SurfSession(models.Model):
    "Model to describe surf sesions."
    surfspot = models.ForeignKey(SurfSpot, on_delete=models.CASCADE)
    datetime = models.DateTimeField(auto_now=False)
    favorite = models.BooleanField(default=False)
    title = models.CharField(max_length=100)
    distance = models.DecimalField(max_digits=5, decimal_places=2)
    calories = models.IntegerField()
    session_time = models.DurationField()
    avg_hr = models.IntegerField()
    max_hr = models.IntegerField()
    aerobic_te = models.DecimalField(max_digits=4, decimal_places=1)
    avg_speed = models.DecimalField(max_digits=4, decimal_places=1)
    max_speed = models.DecimalField(max_digits=4, decimal_places=1)
    training_stress_score = models.DecimalField(max_digits=5, decimal_places=2)
    total_waves = models.IntegerField()
    longest_wave = models.DecimalField(max_digits=4, decimal_places=1)
    max_speed_surf_time = models.DurationField()
    surf_distance = models.DecimalField(max_digits=4, decimal_places=2)
    avg_surf_speed = models.DecimalField(max_digits=4, decimal_places=2)
    moving_time = models.DurationField()
    elapsed_time = models.DurationField()


class SurfRide(models.Model):
    """Model to describe details to each wave surfed in a surf session."""

    surfsession = models.ForeignKey(SurfSession, on_delete=models.CASCADE)
    wave_number = models.IntegerField()
    time = models.DurationField()
    distance = models.DecimalField(max_digits=5, decimal_places=2)
    max_speed = models.DecimalField(max_digits=4, decimal_places=1)
    avg_speed = models.DecimalField(max_digits=4, decimal_places=1)


class Source(models.Model):
    "Model used in WeatherData to distinguish between data sources from public providers."
    name = models.CharField(max_length=20)  # e.g., 'dwd', 'noaa', 'sg', 'meteo'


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
