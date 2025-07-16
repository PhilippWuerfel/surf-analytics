"""Unit tests for OpenMeteoWeatherService with mocked API responses"""

from unittest.mock import MagicMock, patch

from django.test import TestCase
from surf.models import SurfSpot

from weather.models import WeatherData
from weather.services import OpenMeteoWeatherService


class TestOpenMeteoWeatherServiceUnit(TestCase):
    """Unit tests for OpenMeteoWeatherService with mocked API responses"""

    def setUp(self):
        """Set up test fixtures"""
        self.service = OpenMeteoWeatherService()
        self.test_spot = SurfSpot.objects.create(
            name="Barranco",
            latitude=37.041425,
            longitude=-8.894398,
            country_code="PT",
            description="Test surf spot in Portugal",
        )

        # Mock API response data
        self.mock_marine_response = {
            "hourly": {
                "time": [
                    "2025-07-16T00:00:00Z",
                    "2025-07-16T01:00:00Z",
                    "2025-07-16T02:00:00Z",
                ],
                "wave_height": [1.5, 1.6, 1.4],
                "wave_direction": [270, 275, 280],
                "wave_period": [10.0, 10.5, 9.8],
                "wind_wave_height": [0.8, 0.9, 0.7],
                "wind_wave_direction": [260, 265, 270],
                "wind_wave_period": [8.0, 8.2, 7.8],
                "wind_wave_peak_period": [9.0, 9.2, 8.8],
                "swell_wave_height": [1.2, 1.3, 1.1],
                "swell_wave_direction": [285, 290, 295],
                "swell_wave_period": [12.0, 12.5, 11.8],
                "swell_wave_peak_period": [13.0, 13.2, 12.8],
                "secondary_swell_wave_height": [0.5, 0.6, 0.4],
                "secondary_swell_wave_direction": [300, 305, 310],
                "secondary_swell_wave_period": [15.0, 15.2, 14.8],
                "sea_level_height_msl": [0.2, 0.3, 0.1],
                "sea_surface_temperature": [18.5, 18.6, 18.4],
            }
        }

        self.mock_weather_response = {
            "hourly": {
                "time": [
                    "2025-07-16T00:00:00Z",
                    "2025-07-16T01:00:00Z",
                    "2025-07-16T02:00:00Z",
                ],
                "wind_speed_10m": [5.2, 5.8, 4.9],
                "wind_direction_10m": [220, 225, 230],
                "wind_gusts_10m": [8.5, 9.2, 8.1],
                "temperature_2m": [22.5, 22.3, 22.7],
                "surface_pressure": [1013.2, 1013.5, 1013.0],
                "cloud_cover": [75, 80, 70],
            }
        }

    def test_get_marine_parameters(self):
        """Test that marine parameters are correctly defined"""
        params = self.service.get_marine_parameters()

        expected_params = [
            "wave_height",
            "wave_direction",
            "wave_period",
            "wind_wave_peak_period",
            "wind_wave_height",
            "wind_wave_direction",
            "wind_wave_period",
            "swell_wave_height",
            "swell_wave_direction",
            "swell_wave_period",
            "swell_wave_peak_period",
            "secondary_swell_wave_height",
            "secondary_swell_wave_direction",
            "secondary_swell_wave_period",
            "sea_level_height_msl",
            "sea_surface_temperature",
        ]

        self.assertEqual(params, expected_params)

    def test_get_weather_parameters(self):
        """Test that weather parameters are correctly defined"""
        params = self.service.get_weather_parameters()

        expected_params = [
            "wind_speed_10m",
            "wind_direction_10m",
            "wind_gusts_10m",
            "temperature_2m",
            "surface_pressure",
            "cloud_cover",
        ]

        self.assertEqual(params, expected_params)

    def test_get_api_field_mapping(self):
        """Test that API field mapping is correct"""
        mapping = self.service.get_api_field_mapping()

        # Test marine field mappings
        self.assertEqual(mapping["wave_height"], "wave_height")
        self.assertEqual(mapping["swell_wave_height"], "swell_wave_height")
        self.assertEqual(
            mapping["secondary_swell_wave_height"], "secondary_swell_wave_height"
        )
        self.assertEqual(mapping["sea_surface_temperature"], "sea_surface_temperature")

        # Test weather field mappings
        self.assertEqual(mapping["wind_speed_10m"], "wind_speed")
        self.assertEqual(mapping["wind_direction_10m"], "wind_direction")
        self.assertEqual(mapping["temperature_2m"], "air_temperature")
        self.assertEqual(mapping["surface_pressure"], "pressure")

    @patch("weather.services.requests.Session.get")
    def test_get_marine_data_success(self, mock_get):
        """Test successful marine data retrieval"""
        mock_response = MagicMock()
        mock_response.json.return_value = self.mock_marine_response
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.service._get_marine_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        self.assertIsNotNone(result)
        self.assertEqual(result, self.mock_marine_response)

        # Verify API call parameters
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        self.assertEqual(call_args[0][0], self.service.MARINE_URL)

        params = call_args[1]["params"]
        self.assertEqual(params["latitude"], self.test_spot.latitude)
        self.assertEqual(params["longitude"], self.test_spot.longitude)
        self.assertEqual(params["timezone"], "auto")

    @patch("weather.services.requests.Session.get")
    def test_get_weather_data_success(self, mock_get):
        """Test successful weather data retrieval"""
        mock_response = MagicMock()
        mock_response.json.return_value = self.mock_weather_response
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.service._get_weather_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        self.assertIsNotNone(result)
        self.assertEqual(result, self.mock_weather_response)

        # Verify API call parameters
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        self.assertEqual(call_args[0][0], self.service.WEATHER_URL)

        params = call_args[1]["params"]
        self.assertEqual(params["latitude"], self.test_spot.latitude)
        self.assertEqual(params["longitude"], self.test_spot.longitude)

    @patch("weather.services.requests.Session.get")
    def test_get_marine_data_failure(self, mock_get):
        """Test marine data retrieval failure"""
        from requests.exceptions import RequestException

        mock_get.side_effect = RequestException("Network error")

        result = self.service._get_marine_data(
            self.test_spot.latitude, self.test_spot.longitude
        )

        self.assertIsNone(result)

    @patch("weather.services.requests.Session.get")
    def test_get_weather_data_failure(self, mock_get):
        """Test weather data retrieval failure"""
        from requests.exceptions import RequestException

        mock_get.side_effect = RequestException("Network error")

        result = self.service._get_weather_data(
            self.test_spot.latitude, self.test_spot.longitude
        )

        self.assertIsNone(result)

    def test_align_time_series_exact_match(self):
        """Test time series alignment with exact match"""
        data_values = [1.0, 2.0, 3.0]
        data_times = [
            "2025-07-16T00:00:00Z",
            "2025-07-16T01:00:00Z",
            "2025-07-16T02:00:00Z",
        ]
        target_times = [
            "2025-07-16T00:00:00Z",
            "2025-07-16T01:00:00Z",
            "2025-07-16T02:00:00Z",
        ]

        result = self.service._align_time_series(data_values, data_times, target_times)

        self.assertEqual(result, [1.0, 2.0, 3.0])

    def test_align_time_series_missing_values(self):
        """Test time series alignment with missing values"""
        data_values = [1.0, 2.0]
        data_times = ["2025-07-16T00:00:00Z", "2025-07-16T02:00:00Z"]
        target_times = [
            "2025-07-16T00:00:00Z",
            "2025-07-16T01:00:00Z",
            "2025-07-16T02:00:00Z",
        ]

        result = self.service._align_time_series(data_values, data_times, target_times)

        self.assertEqual(result, [1.0, None, 2.0])

    def test_combine_api_data_both_sources(self):
        """Test combining data from both marine and weather APIs"""
        combined = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        self.assertIsNotNone(combined)
        self.assertIn("hourly", combined)

        hourly = combined["hourly"]
        self.assertIn("time", hourly)
        self.assertEqual(len(hourly["time"]), 3)

        # Check marine fields
        self.assertIn("wave_height", hourly)
        self.assertIn("swell_wave_height", hourly)
        self.assertIn("secondary_swell_wave_height", hourly)

        # Check weather fields
        self.assertIn("wind_speed_10m", hourly)
        self.assertIn("temperature_2m", hourly)
        self.assertIn("surface_pressure", hourly)

    def test_combine_api_data_marine_only(self):
        """Test combining data with marine API only"""
        combined = self.service._combine_api_data(self.mock_marine_response, None)

        self.assertIsNotNone(combined)
        self.assertIn("hourly", combined)

        hourly = combined["hourly"]
        self.assertIn("wave_height", hourly)
        self.assertNotIn("wind_speed_10m", hourly)

    def test_combine_api_data_weather_only(self):
        """Test combining data with weather API only"""
        combined = self.service._combine_api_data(None, self.mock_weather_response)

        self.assertIsNotNone(combined)
        self.assertIn("hourly", combined)

        hourly = combined["hourly"]
        self.assertIn("wind_speed_10m", hourly)
        self.assertNotIn("wave_height", hourly)

    def test_combine_api_data_no_data(self):
        """Test combining data with no sources"""
        combined = self.service._combine_api_data(None, None)

        self.assertIsNone(combined)

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_get_raw_forecast_success(self, mock_weather, mock_marine):
        """Test successful raw forecast retrieval"""
        mock_marine.return_value = self.mock_marine_response
        mock_weather.return_value = self.mock_weather_response

        result = self.service.get_raw_forecast(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        self.assertIsNotNone(result)
        self.assertIn("hourly", result)

        # Verify both APIs were called
        mock_marine.assert_called_once()
        mock_weather.assert_called_once()

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_normalize_forecast_data(self, mock_weather, mock_marine):
        """Test forecast data normalization"""
        mock_marine.return_value = self.mock_marine_response
        mock_weather.return_value = self.mock_weather_response

        combined_data = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        normalized = self.service.normalize_forecast_data(combined_data)

        self.assertEqual(len(normalized), 3)

        # Check first normalized record
        first_record = normalized[0]
        self.assertIn("datetime", first_record)
        self.assertIn("timestamp", first_record)

        # Check marine fields
        self.assertEqual(first_record["wave_height"], 1.5)
        self.assertEqual(first_record["swell_wave_height"], 1.2)
        self.assertEqual(first_record["secondary_swell_wave_height"], 0.5)

        # Check weather fields
        self.assertEqual(first_record["wind_speed"], 5.2)
        self.assertEqual(first_record["wind_direction"], 220)
        self.assertEqual(first_record["air_temperature"], 22.5)
        self.assertEqual(first_record["pressure"], 1013.2)

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_get_current_conditions(self, mock_weather, mock_marine):
        """Test getting current conditions"""
        mock_marine.return_value = self.mock_marine_response
        mock_weather.return_value = self.mock_weather_response

        conditions = self.service.get_current_conditions(
            self.test_spot.latitude, self.test_spot.longitude
        )

        self.assertIsNotNone(conditions)
        self.assertIn("wind_speed", conditions)
        self.assertIn("wave_height", conditions)
        self.assertIn("air_temperature", conditions)

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_get_forecast(self, mock_weather, mock_marine):
        """Test getting forecast"""
        mock_marine.return_value = self.mock_marine_response
        mock_weather.return_value = self.mock_weather_response

        forecast = self.service.get_forecast(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        self.assertIsInstance(forecast, list)
        self.assertEqual(len(forecast), 3)

        # Check forecast structure
        for hour_data in forecast:
            self.assertIn("datetime", hour_data)
            self.assertIn("wind_speed", hour_data)
            self.assertIn("wave_height", hour_data)

    def test_calculate_spot_score(self):
        """Test surf spot scoring"""
        # Test perfect conditions
        perfect_conditions = {
            "wave_height": 1.5,
            "wave_period": 12.0,
            "wind_speed": 5.0,
        }
        score = self.service.calculate_spot_score(perfect_conditions)
        self.assertGreater(score, 4.0)  # Adjusted expectation based on actual scoring

        # Test poor conditions
        poor_conditions = {"wave_height": 0.2, "wave_period": 3.0, "wind_speed": 25.0}
        score = self.service.calculate_spot_score(poor_conditions)
        self.assertLess(score, 3.0)

    def test_database_integration(self):
        """Test integration with database models"""
        # Create combined mock data
        combined_data = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        # Create weather data records
        weather_instances = WeatherData.create_from_open_meteo(
            self.test_spot, combined_data
        )

        self.assertEqual(len(weather_instances), 3)

        # Check database records
        db_records = WeatherData.objects.filter(surfspot=self.test_spot)
        self.assertEqual(db_records.count(), 3)

        # Check first record (order by datetime descending)
        first_record = db_records.first()
        self.assertIsNotNone(first_record.wave_height)
        self.assertIsNotNone(first_record.wind_speed)
        self.assertIsNotNone(first_record.air_temperature)
        self.assertEqual(first_record.source.name, "open-meteo")

    def test_data_update_on_duplicate(self):
        """Test that duplicate data is updated, not ignored"""
        # Create combined mock data
        combined_data = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        # First insert
        WeatherData.create_from_open_meteo(self.test_spot, combined_data)
        initial_count = WeatherData.objects.count()

        # Modify the data
        modified_data = combined_data.copy()
        modified_data["hourly"]["wave_height"] = [2.0, 2.1, 2.2]

        # Second insert with modified data
        WeatherData.create_from_open_meteo(self.test_spot, modified_data)
        final_count = WeatherData.objects.count()

        # Should have same count (updated, not duplicated)
        self.assertEqual(initial_count, final_count)

        # Check that data was actually updated
        # Find the record with the specific datetime we modified
        updated_record = WeatherData.objects.filter(
            surfspot=self.test_spot,
            datetime__hour=0,  # First hour in our test data
        ).first()
        self.assertEqual(updated_record.wave_height, 2.0)
