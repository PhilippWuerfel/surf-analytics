from datetime import datetime

from django.db import models
from django.db.models import UniqueConstraint
from django.utils import timezone


class Source(models.Model):
    """Model used in WeatherData to distinguish between data sources from public providers."""

    name = models.CharField(max_length=20)  # e.g., 'dwd', 'noaa', 'sg', 'meteo'
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return str(self.name)


class WeatherData(models.Model):
    """Model to describe weather data based on time in relation to SurfSpot and Source model.

    Data is usually retrieved from public forecast APIs like Open-Meteo Marine API
    and StormGlass, providing surf conditions, wind, swell, and temperature data.
    """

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
    secondary_swell_wave_height = models.FloatField(
        null=True, blank=True, help_text="Secondary swell wave height (m)"
    )
    secondary_swell_wave_direction = models.FloatField(
        null=True, blank=True, help_text="Secondary swell wave direction (degrees)"
    )
    secondary_swell_wave_period = models.FloatField(
        null=True, blank=True, help_text="Secondary swell wave period (seconds)"
    )
    snow_depth = models.FloatField(null=True, blank=True)
    swell_wave_height = models.FloatField(
        null=True, blank=True, help_text="Primary swell wave height (m)"
    )
    swell_wave_direction = models.FloatField(
        null=True, blank=True, help_text="Primary swell wave direction (degrees)"
    )
    swell_wave_period = models.FloatField(
        null=True, blank=True, help_text="Primary swell wave period (seconds)"
    )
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

    # Open-Meteo Marine specific fields
    wind_wave_peak_period = models.FloatField(
        null=True, blank=True, help_text="Wind wave peak period (seconds)"
    )
    swell_wave_peak_period = models.FloatField(
        null=True, blank=True, help_text="Primary swell wave peak period (seconds)"
    )
    sea_level_height_msl = models.FloatField(
        null=True, blank=True, help_text="Sea level height MSL (m)"
    )
    sea_surface_temperature = models.FloatField(
        null=True, blank=True, help_text="Sea surface temperature (°C)"
    )

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["surfspot", "source", "datetime"],
                name="unique_weather_per_spot_source_time",
            ),
        ]
        ordering = ["-datetime"]

    def __str__(self):
        return f"{self.surfspot.name} - {self.datetime} ({self.source.name})"

    def get_as_imperial(self):
        """Return a dictionary of field names and their corresponding values in imperial units."""
        units = self.get_units(unit_system="imperial")
        data = {}
        for field in self._meta.fields:
            field_name = field.name
            if field_name in units:
                value = getattr(self, field_name)
                if value is not None:
                    if "temperature" in field_name:
                        # Convert Celsius to Fahrenheit
                        value = (value * 9 / 5) + 32
                    elif "speed" in field_name or "current_speed" in field_name:
                        # Convert km/h to mph
                        value = value * 0.621371
                    elif (
                        "height" in field_name
                        or "wave_height" in field_name
                        or "sea_level" in field_name
                    ):
                        # Convert meters to feet
                        value = value * 3.28084
                    elif "period" in field_name:
                        # Period remains the same (seconds)
                        pass
                    elif "precipitation" in field_name:
                        # Convert mm to inches
                        value = value * 0.0393701
                    elif "pressure" in field_name:
                        # Convert hPa to inHg
                        value = value * 0.029529983071445
                    elif "visibility" in field_name:
                        # Convert km to miles
                        value = value * 0.621371
                    elif "snow_depth" in field_name:
                        # Convert cm to inches
                        value = value * 0.393701
                    data[field_name] = round(value, 2)
                else:
                    data[field_name] = None
        return data

    @classmethod
    def get_units(cls, unit_system: str = "metric") -> dict:
        """Return a dictionary of field names and their corresponding units."""
        if unit_system == "imperial":
            return {
                "air_temperature": "°F",
                "air_temperature_1000hpa": "°F",
                "air_temperature_100m": "°F",
                "air_temperature_200hpa": "°F",
                "air_temperature_500hpa": "°F",
                "air_temperature_800hpa": "°F",
                "air_temperature_80m": "°F",
                "cloud_cover": "%",
                "current_direction": "°",
                "current_speed": "mph",
                "gust": "mph",
                "humidity": "%",
                "ice_cover": "%",
                "precipitation": "in",
                "pressure": "inHg",
                "sea_level": "ft",
                "secondary_swell_wave_height": "ft",
                "secondary_swell_wave_direction": "°",
                "secondary_swell_wave_period": "s",
                "snow_depth": "in",
                "swell_wave_height": "ft",
                "swell_wave_direction": "°",
                "swell_wave_period": "s",
                "visibility": "mi",
                "water_temperature": "°F",
                "wave_direction": "°",
                "wave_height": "ft",
                "wave_period": "s",
                "wind_direction": "°",
                "wind_direction_1000hpa": "°",
                "wind_direction_100m": "°",
                "wind_direction_200hpa": "°",
                "wind_direction_20m": "°",
                "wind_direction_30m": "°",
                "wind_direction_40m": "°",
                "wind_direction_500hpa": "°",
                "wind_direction_50m": "°",
                "wind_direction_800hpa": "°",
                "wind_direction_80m": "°",
                "wind_speed": "mph",
                "wind_speed_1000hpa": "mph",
                "wind_speed_100m": "mph",
                "wind_speed_200hpa": "mph",
                "wind_speed_20m": "mph",
                "wind_speed_30m": "mph",
                "wind_speed_40m": "mph",
                "wind_speed_500hpa": "mph",
                "wind_speed_50m": "mph",
                "wind_speed_800hpa": "mph",
                "wind_speed_80m": "mph",
                "wind_wave_direction": "°",
                "wind_wave_height": "ft",
                "wind_wave_period": "s",
                "wind_wave_peak_period": "s",
                "swell_wave_peak_period": "s",
                "sea_level_height_msl": "ft",
                "sea_surface_temperature": "°F",
            }
        else:
            return {
                "air_temperature": "°C",
                "air_temperature_1000hpa": "°C",
                "air_temperature_100m": "°C",
                "air_temperature_200hpa": "°C",
                "air_temperature_500hpa": "°C",
                "air_temperature_800hpa": "°C",
                "air_temperature_80m": "°C",
                "cloud_cover": "%",
                "current_direction": "°",
                "current_speed": "km/h",
                "gust": "km/h",
                "humidity": "%",
                "ice_cover": "%",
                "precipitation": "mm",
                "pressure": "hPa",
                "sea_level": "m",
                "secondary_swell_wave_height": "m",
                "secondary_swell_wave_direction": "°",
                "secondary_swell_wave_period": "s",
                "snow_depth": "cm",
                "swell_wave_height": "m",
                "swell_wave_direction": "°",
                "swell_wave_period": "s",
                "visibility": "km",
                "water_temperature": "°C",
                "wave_direction": "°",
                "wave_height": "m",
                "wave_period": "s",
                "wind_direction": "°",
                "wind_direction_1000hpa": "°",
                "wind_direction_100m": "°",
                "wind_direction_200hpa": "°",
                "wind_direction_20m": "°",
                "wind_direction_30m": "°",
                "wind_direction_40m": "°",
                "wind_direction_500hpa": "°",
                "wind_direction_50m": "°",
                "wind_direction_800hpa": "°",
                "wind_direction_80m": "°",
                "wind_speed": "km/h",
                "wind_speed_1000hpa": "km/h",
                "wind_speed_100m": "km/h",
                "wind_speed_200hpa": "km/h",
                "wind_speed_20m": "km/h",
                "wind_speed_30m": "km/h",
                "wind_speed_40m": "km/h",
                "wind_speed_500hpa": "km/h",
                "wind_speed_50m": "km/h",
                "wind_speed_800hpa": "km/h",
                "wind_speed_80m": "km/h",
                "wind_wave_direction": "°",
                "wind_wave_height": "m",
                "wind_wave_period": "s",
                "wind_wave_peak_period": "s",
                "swell_wave_peak_period": "s",
                "sea_level_height_msl": "m",
                "sea_surface_temperature": "°C",
            }

    # API key -> DB field mappings for Open-Meteo data
    _MARINE_FIELD_MAP = {
        "wave_height": "wave_height",
        "wave_direction": "wave_direction",
        "wave_period": "wave_period",
        "wind_wave_height": "wind_wave_height",
        "wind_wave_direction": "wind_wave_direction",
        "wind_wave_period": "wind_wave_period",
        "wind_wave_peak_period": "wind_wave_peak_period",
        "swell_wave_height": "swell_wave_height",
        "swell_wave_direction": "swell_wave_direction",
        "swell_wave_period": "swell_wave_period",
        "swell_wave_peak_period": "swell_wave_peak_period",
        "secondary_swell_wave_height": "secondary_swell_wave_height",
        "secondary_swell_wave_direction": "secondary_swell_wave_direction",
        "secondary_swell_wave_period": "secondary_swell_wave_period",
        "sea_level_height_msl": "sea_level_height_msl",
        "sea_surface_temperature": "sea_surface_temperature",
    }
    _WEATHER_FIELD_MAP = {
        "wind_speed_10m": "wind_speed",
        "wind_direction_10m": "wind_direction",
        "wind_gusts_10m": "gust",
        "temperature_2m": "air_temperature",
        "surface_pressure": "pressure",
        "cloud_cover": "cloud_cover",
    }

    @classmethod
    def create_from_open_meteo(cls, surfspot, raw_data):
        """Create WeatherData instances from combined Open-Meteo API response.

        Only updates DB fields whose API keys are present in the response,
        preventing NULL overwrites when one API source fails.
        """
        source, created = Source.objects.get_or_create(name="open-meteo")

        weather_instances = []
        hours_data = raw_data.get("hourly", {})
        all_field_map = {**cls._MARINE_FIELD_MAP, **cls._WEATHER_FIELD_MAP}

        def safe_get(key, index):
            if key not in hours_data:
                return None
            values = hours_data[key]
            if not isinstance(values, list) or index >= len(values):
                return None
            value = values[index]
            return float(value) if value is not None else None

        for hour_data, time_str in enumerate(hours_data.get("time", [])):
            dt = datetime.fromisoformat(time_str.replace("Z", "+00:00"))
            dt = timezone.make_aware(dt.replace(tzinfo=None))

            kwargs = {
                "surfspot": surfspot,
                "source": source,
                "datetime": dt,
                "created_at": timezone.now(),
            }
            for api_key, db_field in all_field_map.items():
                kwargs[db_field] = safe_get(api_key, hour_data)

            weather_instances.append(cls(**kwargs))

        # Only update fields whose API keys are present in the response
        update_fields = ["created_at"]
        for api_key, db_field in all_field_map.items():
            if api_key in hours_data:
                update_fields.append(db_field)

        cls.objects.bulk_create(
            weather_instances,
            update_conflicts=True,
            unique_fields=["surfspot", "source", "datetime"],
            update_fields=update_fields,
        )

        return weather_instances

    @classmethod
    def create_from_stormglass(cls, surfspot, raw_data):
        """Create WeatherData instances from StormGlass API response."""
        # Get or create StormGlass source
        source, created = Source.objects.get_or_create(name="stormglass")

        weather_instances = []
        hours_data = raw_data.get("hours", [])

        for hour_data in hours_data:
            # Parse time string to datetime
            dt = datetime.fromisoformat(hour_data["time"].replace("Z", "+00:00"))
            # Convert to Django timezone-aware datetime
            dt = timezone.make_aware(dt.replace(tzinfo=None))

            # Helper function to safely get value from StormGlass multi-source data
            def safe_get_stormglass(key, data):
                if key not in data:
                    return None
                value = data[key]
                if isinstance(value, dict):
                    # StormGlass provides multiple sources, prioritize "sg" (Storm Glass AI)
                    # which automatically chooses the best weather source by location
                    if "sg" in value and value["sg"] is not None:
                        return float(value["sg"])

                    # Fallback to first available source if sg not available
                    for source_value in value.values():
                        if source_value is not None:
                            return float(source_value)
                    return None
                else:
                    return float(value) if value is not None else None

            # Create weather data instance with StormGlass field mappings
            weather_data = cls(
                surfspot=surfspot,
                source=source,
                datetime=dt,
                created_at=timezone.now(),  # make sure to update created_at as it is used to determine last update
                # Core wave data
                wave_height=safe_get_stormglass("waveHeight", hour_data),
                wave_direction=safe_get_stormglass("waveDirection", hour_data),
                wave_period=safe_get_stormglass("wavePeriod", hour_data),
                # Wind wave data
                wind_wave_height=safe_get_stormglass("windWaveHeight", hour_data),
                wind_wave_direction=safe_get_stormglass("windWaveDirection", hour_data),
                wind_wave_period=safe_get_stormglass("windWavePeriod", hour_data),
                # Primary swell data
                swell_wave_height=safe_get_stormglass("swellHeight", hour_data),
                swell_wave_direction=safe_get_stormglass("swellDirection", hour_data),
                swell_wave_period=safe_get_stormglass("swellPeriod", hour_data),
                # Secondary swell data
                secondary_swell_wave_height=safe_get_stormglass(
                    "secondarySwellHeight", hour_data
                ),
                secondary_swell_wave_direction=safe_get_stormglass(
                    "secondarySwellDirection", hour_data
                ),
                secondary_swell_wave_period=safe_get_stormglass(
                    "secondarySwellPeriod", hour_data
                ),
                # Environmental data
                sea_level=safe_get_stormglass("seaLevel", hour_data),
                sea_level_height_msl=safe_get_stormglass("seaLevel", hour_data),
                water_temperature=safe_get_stormglass("waterTemperature", hour_data),
                air_temperature=safe_get_stormglass("airTemperature", hour_data),
                wind_speed=safe_get_stormglass("windSpeed", hour_data),
                wind_direction=safe_get_stormglass("windDirection", hour_data),
                gust=safe_get_stormglass("gust", hour_data),
                pressure=safe_get_stormglass("pressure", hour_data),
                cloud_cover=safe_get_stormglass("cloudCover", hour_data),
                humidity=safe_get_stormglass("humidity", hour_data),
                precipitation=safe_get_stormglass("precipitation", hour_data),
                visibility=safe_get_stormglass("visibility", hour_data),
                current_speed=safe_get_stormglass("currentSpeed", hour_data),
                current_direction=safe_get_stormglass("currentDirection", hour_data),
                ice_cover=safe_get_stormglass("iceCover", hour_data),
                snow_depth=safe_get_stormglass("snowDepth", hour_data),
            )
            weather_instances.append(weather_data)

        # Bulk create to improve performance
        # Use update_conflicts to ensure fresh data overwrites old data
        cls.objects.bulk_create(
            weather_instances,
            update_conflicts=True,
            unique_fields=["surfspot", "source", "datetime"],
            update_fields=[
                "created_at",
                "wave_height",
                "wave_direction",
                "wave_period",
                "wind_wave_height",
                "wind_wave_direction",
                "wind_wave_period",
                "swell_wave_height",
                "swell_wave_direction",
                "swell_wave_period",
                "secondary_swell_wave_height",
                "secondary_swell_wave_direction",
                "secondary_swell_wave_period",
                "sea_level",
                "sea_level_height_msl",
                "water_temperature",
                "air_temperature",
                "wind_speed",
                "wind_direction",
                "gust",
                "pressure",
                "cloud_cover",
                "humidity",
                "precipitation",
                "visibility",
                "current_speed",
                "current_direction",
                "ice_cover",
                "snow_depth",
            ],
        )

        return weather_instances


class TideConstituent(models.Model):
    """FES2022b harmonic constants for a single surf spot (extracted once)."""

    surfspot = models.OneToOneField(
        "surf.SurfSpot",
        on_delete=models.CASCADE,
        related_name="tide_constants",
    )
    data = models.JSONField(
        help_text="FES2022b harmonic constants: {constituent: [real, imag], ...}"
    )
    extracted_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        count = len(self.data) if self.data else 0
        return f"{self.surfspot.name} - {count} constituents"


class TidePrediction(models.Model):
    """Predicted tide height at a specific time for a surf spot."""

    surfspot = models.ForeignKey(
        "surf.SurfSpot",
        on_delete=models.CASCADE,
        related_name="tide_predictions",
    )
    datetime = models.DateTimeField()
    height = models.FloatField(help_text="Tide height MSL (m)")
    is_high = models.BooleanField(default=False)
    is_low = models.BooleanField(default=False)

    class Meta:
        constraints = [
            UniqueConstraint(
                fields=["surfspot", "datetime"],
                name="unique_tide_per_spot_time",
            ),
        ]
        ordering = ["datetime"]
        indexes = [models.Index(fields=["surfspot", "datetime"])]

    def __str__(self):
        label = ""
        if self.is_high:
            label = " HIGH"
        elif self.is_low:
            label = " LOW"
        return f"{self.surfspot.name} - {self.datetime:%Y-%m-%d %H:%M} {self.height:+.2f}m{label}"
