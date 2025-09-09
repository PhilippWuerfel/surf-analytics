"""Integration tests for OpenMeteoWeatherService with real API calls."""

from datetime import datetime

import pytest
from django.test import TestCase

from surf.models import SurfSpot
from weather.models import WeatherData
from weather.services import OpenMeteoWeatherService


@pytest.mark.integration
class TestOpenMeteoWeatherServiceIntegration(TestCase):
    """Integration tests for OpenMeteoWeatherService with real API calls."""

    def setUp(self):
        """Set up test fixtures."""
        self.service = OpenMeteoWeatherService()
        self.test_spot = SurfSpot.objects.create(
            name="Barranco",
            latitude=37.041425,
            longitude=-8.894398,
            country_code="PT",
            description="Real surf spot in Sagres, Portugal",
        )

    def test_real_api_get_marine_data(self):
        """Test real marine API call for Barranco, Portugal."""
        result = self.service._get_marine_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        # Verify we got real data
        assert result is not None
        assert "hourly" in result

        hourly = result["hourly"]
        assert "time" in hourly
        assert "wave_height" in hourly
        assert "wave_direction" in hourly
        assert "swell_wave_height" in hourly
        assert "secondary_swell_wave_height" in hourly
        assert "sea_surface_temperature" in hourly

        # Check we have reasonable data
        assert len(hourly["time"]) > 0

        # Verify data types and ranges
        wave_heights = [h for h in hourly["wave_height"] if h is not None]
        if wave_heights:
            assert all(isinstance(h, int | float) for h in wave_heights)
            assert all(
                0 <= h <= 20 for h in wave_heights
            )  # Reasonable wave height range

    def test_real_api_get_weather_data(self):
        """Test real weather API call for Barranco, Portugal."""
        result = self.service._get_weather_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        # Verify we got real data
        assert result is not None
        assert "hourly" in result

        hourly = result["hourly"]
        assert "time" in hourly
        assert "wind_speed_10m" in hourly
        assert "wind_direction_10m" in hourly
        assert "temperature_2m" in hourly
        assert "surface_pressure" in hourly

        # Check we have reasonable data
        assert len(hourly["time"]) > 0

        # Verify data types and ranges
        wind_speeds = [w for w in hourly["wind_speed_10m"] if w is not None]
        if wind_speeds:
            assert all(isinstance(w, int | float) for w in wind_speeds)
            assert all(
                0 <= w <= 100 for w in wind_speeds
            )  # Reasonable wind speed range

        temperatures = [t for t in hourly["temperature_2m"] if t is not None]
        if temperatures:
            assert all(isinstance(t, int | float) for t in temperatures)
            assert all(
                -20 <= t <= 50 for t in temperatures
            )  # Reasonable temperature range

    def test_real_api_get_raw_forecast(self):
        """Test real combined API call for Barranco, Portugal."""
        result = self.service.get_raw_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=48
        )

        # Verify we got combined data
        assert result is not None
        assert "hourly" in result

        hourly = result["hourly"]
        assert "time" in hourly

        # Check for marine data
        assert "wave_height" in hourly
        assert "swell_wave_height" in hourly
        assert "secondary_swell_wave_height" in hourly

        # Check for weather data
        assert "wind_speed_10m" in hourly
        assert "temperature_2m" in hourly

        # Verify we have about 48 hours of data
        assert len(hourly["time"]) > 40
        assert len(hourly["time"]) < 80

    def test_real_api_get_forecast(self):
        """Test real forecast for Barranco, Portugal."""
        forecast = self.service.get_forecast(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        # Verify we got real forecast
        assert isinstance(forecast, list)
        assert len(forecast) > 20  # Should have ~24 hours

        # Check first forecast hour
        first_hour = forecast[0]
        assert "datetime" in first_hour
        assert "timestamp" in first_hour
        assert "wave_height" in first_hour
        assert "wind_speed" in first_hour
        assert "air_temperature" in first_hour

        # Verify datetime is reasonable
        assert isinstance(first_hour["datetime"], datetime)

        # Check all forecast hours have required fields
        for hour_data in forecast:
            assert "datetime" in hour_data
            assert "wind_speed" in hour_data
            assert "wave_height" in hour_data

    def test_real_api_database_integration(self):
        """Test real API data integration with database for Barranco, Portugal."""
        # Get real forecast data
        raw_data = self.service.get_raw_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=12
        )

        assert raw_data is not None

        # Create database records from real data
        weather_instances = WeatherData.create_from_open_meteo(self.test_spot, raw_data)

        assert len(weather_instances) > 0

        # Verify database records
        db_records = WeatherData.objects.filter(surfspot=self.test_spot)
        assert db_records.count() == len(weather_instances)

        # Check first record has real data
        first_record = db_records.first()
        assert first_record.wave_height is not None
        assert first_record.wind_speed is not None
        assert first_record.air_temperature is not None
        assert first_record.source.name == "open-meteo"

        # Verify reasonable values in database
        if first_record.wave_height is not None:
            assert first_record.wave_height > 0
            assert first_record.wave_height < 20

        if first_record.wind_speed is not None:
            assert first_record.wind_speed >= 0
            assert first_record.wind_speed < 100

        if first_record.air_temperature is not None:
            assert first_record.air_temperature > -20
            assert first_record.air_temperature < 50

    def test_real_api_data_update_on_duplicate(self):
        """Test real API data update behavior for Barranco, Portugal."""
        # First API call
        raw_data_1 = self.service.get_raw_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=6
        )

        assert raw_data_1 is not None

        # Create initial records
        weather_instances_1 = WeatherData.create_from_open_meteo(
            self.test_spot, raw_data_1
        )
        initial_count = WeatherData.objects.count()

        # Second API call (should get updated data)
        raw_data_2 = self.service.get_raw_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=6
        )

        assert raw_data_2 is not None

        # Create records again (should update existing)
        WeatherData.create_from_open_meteo(self.test_spot, raw_data_2)
        final_count = WeatherData.objects.count()

        # Should have same count (updated, not duplicated)
        assert initial_count == final_count

        # Verify records were updated (timestamps should be recent)
        recent_records = WeatherData.objects.filter(
            surfspot=self.test_spot, created_at__gte=weather_instances_1[0].created_at
        )
        assert recent_records.count() > 0
