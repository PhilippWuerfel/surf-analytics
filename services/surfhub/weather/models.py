from django.db import models


class Source(models.Model):
    """Model used in WeatherData to distinguish between data sources from public providers."""

    name = models.CharField(max_length=20)  # e.g., 'dwd', 'noaa', 'sg', 'meteo'
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.name)


class WeatherData(models.Model):
    """Model to describe weather data based on time in relation to SurfSpot and Source model.
    Data is usually retrieved from public forecast APIs like StormGlass."""

    API_CALL_MAP = {
        "airTemperature": "air_temperature",
        "airTemperature1000hpa": "air_temperature_1000hpa",
        "airTemperature100m": "air_temperature_100m",
        "airTemperature200hpa": "air_temperature_200hpa",
        "airTemperature500hpa": "air_temperature_500hpa",
        "airTemperature800hpa": "air_temperature_800hpa",
        "airTemperature80m": "air_temperature_80m",
        "cloudCover": "cloud_cover",
        "currentDirection": "current_direction",
        "currentSpeed": "current_speed",
        "gust": "gust",
        "humidity": "humidity",
        "iceCover": "ice_cover",
        "precipitation": "precipitation",
        "pressure": "pressure",
        "seaLevel": "sea_level",
        "secondarySwellDirection": "secondary_swell_direction",
        "secondarySwellHeight": "secondary_swell_height",
        "secondarySwellPeriod": "secondary_swell_period",
        "snowDepth": "snow_depth",
        "swellDirection": "swell_direction",
        "swellHeight": "swell_height",
        "swellPeriod": "swell_period",
        "time": "datetime",
        "visibility": "visibility",
        "waterTemperature": "water_temperature",
        "waveDirection": "wave_direction",
        "waveHeight": "wave_height",
        "wavePeriod": "wave_period",
        "windDirection": "wind_direction",
        "windDirection1000hpa": "wind_direction_1000hpa",
        "windDirection100m": "wind_direction_100m",
        "windDirection200hpa": "wind_direction_200hpa",
        "windDirection20m": "wind_direction_20m",
        "windDirection30m": "wind_direction_30m",
        "windDirection40m": "wind_direction_40m",
        "windDirection500hpa": "wind_direction_500hpa",
        "windDirection50m": "wind_direction_50m",
        "windDirection800hpa": "wind_direction_800hpa",
        "windDirection80m": "wind_direction_80m",
        "windSpeed": "wind_speed",
        "windSpeed1000hpa": "wind_speed_1000hpa",
        "windSpeed100m": "wind_speed_100m",
        "windSpeed200hpa": "wind_speed_200hpa",
        "windSpeed20m": "wind_speed_20m",
        "windSpeed30m": "wind_speed_30m",
        "windSpeed40m": "wind_speed_40m",
        "windSpeed500hpa": "wind_speed_500hpa",
        "windSpeed50m": "wind_speed_50m",
        "windSpeed800hpa": "wind_speed_800hpa",
        "windSpeed80m": "wind_speed_80m",
        "windWaveDirection": "wind_wave_direction",
        "windWaveHeight": "wind_wave_height",
        "windWavePeriod": "wind_wave_period",
    }

    # Foreign key relationships
    surfspot = models.ForeignKey(
        "surf.SurfSpot", on_delete=models.CASCADE, related_name="weather_data"
    )
    source = models.ForeignKey(Source, on_delete=models.CASCADE)
    datetime = models.DateTimeField()

    # Weather attributes (all from StormGlass API)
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

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ["surfspot", "source", "datetime"]
        ordering = ["-datetime"]

    def __str__(self):
        return f"{self.surfspot.name} - {self.datetime} ({self.source.name})"
