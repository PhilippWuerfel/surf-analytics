"""Test case for handling duplicate datetime entries in WeatherData."""

from datetime import datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from surf.models import SurfSpot
from weather.models import Source, WeatherData
from weather.services import weather_service_manager

User = get_user_model()


class DuplicateDatetimeTest(TestCase):
    """Test handling of multiple WeatherData objects with same datetime."""

    def setUp(self):
        """Set up test data."""
        self.user = User.objects.create_user(
            email="test@example.com", password="testpass123"
        )

        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            country_code="PT",
            latitude=39.4158,
            longitude=-9.4161,
            created_by=self.user,
        )

        # Create sources
        self.open_meteo_source, _ = Source.objects.get_or_create(name="open-meteo")
        self.stormglass_source, _ = Source.objects.get_or_create(name="stormglass")

        self.weather_service_manager = weather_service_manager

    def test_get_forecast_from_db_with_duplicates_different_sources(self):
        """Test get_forecast_from_db returns newest data and deduplicates when duplicates exist from different sources."""
        forecast_time = timezone.now().replace(
            minute=0, second=0, microsecond=0
        ) + timedelta(hours=1)

        # Create old weather data first (OpenMeteo)
        old_weather = WeatherData.objects.create(
            surfspot=self.spot,
            source=self.open_meteo_source,
            datetime=forecast_time,
            wave_height=1.5,
            wind_speed=10.0,
            air_temperature=20.0,
        )

        # Small delay to ensure different created_at times
        import time

        time.sleep(0.01)

        # Create newer weather data (StormGlass) - newer fetch, better data
        new_weather = WeatherData.objects.create(
            surfspot=self.spot,
            source=self.stormglass_source,
            datetime=forecast_time,  # Same forecast time!
            wave_height=2.1,  # Different (more accurate) data
            wind_speed=8.5,
            air_temperature=22.0,
        )

        # Verify created_at times are different
        assert new_weather.created_at > old_weather.created_at, (
            "New data should have later created_at"
        )

        # Test get_forecast_from_db
        forecast_data = self.weather_service_manager.get_forecast_from_db(
            self.spot, hours=24
        )

        # Count how many entries we get for our test datetime (should be exactly 1 due to deduplication)
        matching_forecasts = [f for f in forecast_data if f.datetime == forecast_time]

        # Verify deduplication: should only get one entry per datetime
        assert len(matching_forecasts) == 1, (
            f"Expected 1 forecast for datetime (deduplication), got {len(matching_forecasts)}"
        )

        # Verify newest data is returned
        matching_forecast = matching_forecasts[0]
        assert matching_forecast.wave_height == 2.1, (
            f"Should get newer wave height, got {matching_forecast['wave_height']}"
        )
        assert matching_forecast.wind_speed == 8.5, (
            f"Should get newer wind speed, got {matching_forecast['wind_speed']}"
        )
        assert matching_forecast.air_temperature == 22.0, (
            f"Should get newer air temperature, got {matching_forecast['air_temperature']}"
        )

    def test_get_forecast_from_db_with_duplicates_same_source_refetch(self):
        """Test get_forecast_from_db with corrected data from same source."""
        forecast_time = timezone.now().replace(
            minute=0, second=0, microsecond=0
        ) + timedelta(hours=2)

        # Initial fetch with incorrect data
        _ = WeatherData.objects.create(
            surfspot=self.spot,
            source=self.open_meteo_source,
            datetime=forecast_time,
            wave_height=1.0,  # Initial forecast
            wind_speed=15.0,
            wave_direction=180.0,
        )

        # Small delay to ensure different created_at times
        import time

        time.sleep(0.01)

        # Refetch same source with updated/corrected data (using update_or_create for same source)
        _, _ = WeatherData.objects.update_or_create(
            surfspot=self.spot,
            source=self.open_meteo_source,  # Same source
            datetime=forecast_time,  # Same forecast time
            defaults={
                "wave_height": 1.8,  # Updated forecast
                "wind_speed": 12.0,
                "wave_direction": 225.0,
            },
        )

        # Test get_forecast_from_db
        forecast_data = self.weather_service_manager.get_forecast_from_db(
            self.spot, hours=24
        )

        # Find the entry for our test datetime
        matching_forecast = None
        for forecast in forecast_data:
            if forecast.datetime == forecast_time:
                matching_forecast = forecast
                break

        # Should get the updated data
        assert matching_forecast is not None, "Should find forecast for test datetime"
        assert matching_forecast.wave_height == 1.8, (
            f"Should get updated wave height, got {matching_forecast['wave_height']}"
        )
        assert matching_forecast.wind_speed == 12.0, (
            f"Should get updated wind speed, got {matching_forecast['wind_speed']}"
        )
        assert matching_forecast.wave_direction == 225.0, (
            f"Should get updated wave direction, got {matching_forecast['wave_direction']}"
        )

    def test_get_forecast_from_db_multiple_days_with_duplicates(self):
        """Test 3-day forecast with multiple entries per datetime."""
        now = timezone.now().replace(minute=0, second=0, microsecond=0)

        # Create forecast data with duplicates for multiple days
        expected_forecasts = []
        for day in range(3):  # 3 days of forecasts
            for hour in [6, 12, 18]:  # 3 times per day
                forecast_time = now + timedelta(days=day, hours=hour)

                # Old fetch (OpenMeteo)
                WeatherData.objects.create(
                    surfspot=self.spot,
                    source=self.open_meteo_source,
                    datetime=forecast_time,
                    wave_height=1.0 + day * 0.5,  # Varies by day
                    wind_speed=10.0,
                    wave_direction=180.0,
                )

                # Small delay to ensure different created_at times
                import time

                time.sleep(0.01)

                # New fetch (StormGlass) - better data
                expected_wave_height = (1.0 + day * 0.5) + 0.3  # Better accuracy
                WeatherData.objects.create(
                    surfspot=self.spot,
                    source=self.stormglass_source,
                    datetime=forecast_time,
                    wave_height=expected_wave_height,
                    wind_speed=8.0,
                    wave_direction=225.0,
                )

                expected_forecasts.append(
                    {
                        "datetime": forecast_time,
                        "wave_height": expected_wave_height,
                        "wind_speed": 8.0,
                        "wave_direction": 225.0,
                    }
                )

        # Test get_forecast_from_db (72 hours = 3 days)
        forecast_data = self.weather_service_manager.get_forecast_from_db(
            self.spot, hours=72
        )

        # Filter to our test datetimes
        test_forecasts = [
            f
            for f in forecast_data
            if f.datetime in [exp["datetime"] for exp in expected_forecasts]
        ]

        # Verify we get correct number of unique forecasts
        assert len(test_forecasts) == 9, (
            f"Expected 9 unique forecasts, got {len(test_forecasts)}"
        )

        # Verify each forecast has the newest data
        for expected in expected_forecasts:
            matching_forecast = None
            for forecast in test_forecasts:
                if forecast.datetime == expected["datetime"]:
                    matching_forecast = forecast
                    break

            assert matching_forecast is not None, (
                f"Should find forecast for {expected['datetime']}"
            )
            assert matching_forecast.wave_height == expected["wave_height"], (
                f"Wrong wave height for {expected['datetime']}: expected {expected['wave_height']}, got {matching_forecast['wave_height']}"
            )
            assert matching_forecast.wind_speed == expected["wind_speed"], (
                f"Wrong wind speed for {expected['datetime']}: expected {expected['wind_speed']}, got {matching_forecast['wind_speed']}"
            )

    def test_database_ordering_query_directly(self):
        """Test the actual database query ordering to verify our approach."""
        forecast_time = timezone.now().replace(
            minute=0, second=0, microsecond=0
        ) + timedelta(hours=1)

        # Create test data - old data first, then new data
        old_data = WeatherData.objects.create(
            surfspot=self.spot,
            source=self.open_meteo_source,
            datetime=forecast_time,
            wave_height=1.0,
        )

        # Small delay to ensure different created_at times
        import time

        time.sleep(0.1)

        new_data = WeatherData.objects.create(
            surfspot=self.spot,
            source=self.stormglass_source,
            datetime=forecast_time,  # Same forecast time!
            wave_height=2.0,
        )

        # Verify created_at is different
        assert new_data.created_at > old_data.created_at, (
            "New data should have later created_at"
        )

        # Test the exact query used in get_forecast_from_db
        query_result = self.spot.weather_data.filter(
            datetime__range=(
                forecast_time - timedelta(minutes=1),
                forecast_time + timedelta(minutes=1),
            )
        ).order_by("datetime", "-created_at")

        # Should get newer data first
        first_result = query_result.first()
        assert first_result.id == new_data.id, (
            "Should get most recently created data first"
        )
        assert first_result.wave_height == 2.0, "Should get newer wave height"

        # Verify we have both entries but in correct order
        all_results = list(query_result)
        assert len(all_results) == 2, "Should have both entries"
        assert all_results[0].id == new_data.id, "Newer data should be first"
        assert all_results[1].id == old_data.id, "Older data should be second"
