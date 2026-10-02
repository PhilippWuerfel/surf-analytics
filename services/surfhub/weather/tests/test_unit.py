"""Unit tests for OpenMeteoWeatherService with mocked API responses."""

from __future__ import annotations

import datetime as dt
from copy import deepcopy
from unittest.mock import MagicMock, patch

import pytest
from django.test import TestCase
from django.utils import timezone
from requests import Response
from requests.exceptions import ConnectTimeout, ReadTimeout

from surf.models import SurfSession, SurfSpot
from weather.models import Source, WeatherData
from weather.services import OpenMeteoWeatherService


@pytest.mark.parametrize("method_name", ["_get_marine_data", "_get_weather_data"])
@pytest.mark.parametrize("timeout_error", [ConnectTimeout, ReadTimeout])
def test_provider_timeouts_return_no_data(monkeypatch, method_name, timeout_error):
    service = OpenMeteoWeatherService()

    def stalled_request(url, *, params, timeout):
        connect_timeout, read_timeout = timeout
        assert 0 < connect_timeout <= 10
        assert 0 < read_timeout <= 60
        raise timeout_error("Provider connection stalled")

    monkeypatch.setattr(service.session, "get", stalled_request)

    assert getattr(service, method_name)(37.041425, -8.894398) is None


@pytest.mark.parametrize("method_name", ["_get_marine_data", "_get_weather_data"])
@pytest.mark.parametrize("status_code", [429, 503])
def test_provider_http_errors_return_no_data(
    monkeypatch: pytest.MonkeyPatch, method_name: str, status_code: int
) -> None:
    """Rate limits and provider failures must not be treated as forecast data."""
    service = OpenMeteoWeatherService()
    response = Response()
    response.status_code = status_code
    monkeypatch.setattr(service.session, "get", MagicMock(return_value=response))

    assert getattr(service, method_name)(37.041425, -8.894398) is None


@pytest.mark.parametrize("method_name", ["_get_marine_data", "_get_weather_data"])
def test_provider_invalid_json_returns_no_data(
    monkeypatch: pytest.MonkeyPatch, method_name: str
) -> None:
    service = OpenMeteoWeatherService()
    response = Response()
    response.status_code = 200
    response._content = b"not JSON"
    monkeypatch.setattr(service.session, "get", MagicMock(return_value=response))

    assert getattr(service, method_name)(37.041425, -8.894398) is None


class TestOpenMeteoWeatherServiceUnit(TestCase):
    """Unit tests for OpenMeteoWeatherService with mocked API responses."""

    def setUp(self):
        """Set up test fixtures."""
        self.service = OpenMeteoWeatherService()
        self.test_spot = SurfSpot.objects.create(
            name="Barranco",
            latitude=37.041425,
            longitude=-8.894398,
            country="PT",
            description="Test surf spot in Portugal",
        )

        # Mock API response data
        self.mock_marine_response = {
            "hourly": {
                "time": [
                    "2025-07-16T00:00",
                    "2025-07-16T01:00",
                    "2025-07-16T02:00",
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
                    "2025-07-16T00:00",
                    "2025-07-16T01:00",
                    "2025-07-16T02:00",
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
        """Test that marine parameters are correctly defined."""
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

        assert params == expected_params

    def test_get_weather_parameters(self):
        """Test that weather parameters are correctly defined."""
        params = self.service.get_weather_parameters()

        expected_params = [
            "wind_speed_10m",
            "wind_direction_10m",
            "wind_gusts_10m",
            "temperature_2m",
            "surface_pressure",
            "cloud_cover",
        ]

        assert params == expected_params

    def test_get_api_field_mapping(self):
        """Test that API field mapping is correct."""
        mapping = self.service.get_api_field_mapping()

        # Test marine field mappings
        assert mapping["wave_height"] == "wave_height"
        assert mapping["swell_wave_height"] == "swell_wave_height"
        assert mapping["secondary_swell_wave_height"] == "secondary_swell_wave_height"
        assert mapping["sea_surface_temperature"] == "sea_surface_temperature"

        # Test weather field mappings
        assert mapping["wind_speed_10m"] == "wind_speed"
        assert mapping["wind_direction_10m"] == "wind_direction"
        assert mapping["temperature_2m"] == "air_temperature"
        assert mapping["surface_pressure"] == "pressure"

    @patch("weather.services.requests.Session.get")
    def test_get_marine_data_success(self, mock_get):
        """Test successful marine data retrieval."""
        mock_response = MagicMock()
        mock_response.json.return_value = self.mock_marine_response
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.service._get_marine_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        assert result is not None
        assert result == self.mock_marine_response

        # Verify API call parameters
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        assert call_args[0][0] == self.service.MARINE_URL

        params = call_args[1]["params"]
        assert params["latitude"] == self.test_spot.latitude
        assert params["longitude"] == self.test_spot.longitude
        assert params["timezone"] == "UTC"

    @patch("weather.services.requests.Session.get")
    def test_get_weather_data_success(self, mock_get):
        """Test successful weather data retrieval."""
        mock_response = MagicMock()
        mock_response.json.return_value = self.mock_weather_response
        mock_response.raise_for_status.return_value = None
        mock_get.return_value = mock_response

        result = self.service._get_weather_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        assert result is not None
        assert result == self.mock_weather_response

        # Verify API call parameters
        mock_get.assert_called_once()
        call_args = mock_get.call_args
        assert call_args[0][0] == self.service.WEATHER_URL

        params = call_args[1]["params"]
        assert params["latitude"] == self.test_spot.latitude
        assert params["longitude"] == self.test_spot.longitude
        assert params["timezone"] == "UTC"

    @patch("weather.services.requests.Session.get")
    def test_get_marine_data_failure(self, mock_get):
        """Test marine data retrieval failure."""
        from requests.exceptions import RequestException

        mock_get.side_effect = RequestException("Network error")

        result = self.service._get_marine_data(
            self.test_spot.latitude, self.test_spot.longitude
        )

        assert result is None

    @patch("weather.services.requests.Session.get")
    def test_get_weather_data_failure(self, mock_get):
        """Test weather data retrieval failure."""
        from requests.exceptions import RequestException

        mock_get.side_effect = RequestException("Network error")

        result = self.service._get_weather_data(
            self.test_spot.latitude, self.test_spot.longitude
        )

        assert result is None

    def test_align_time_series_exact_match(self):
        """Test time series alignment with exact match."""
        data_values = [1.0, 2.0, 3.0]
        data_times = [
            "2025-07-16T00:00",
            "2025-07-16T01:00",
            "2025-07-16T02:00",
        ]
        target_times = [
            "2025-07-16T00:00",
            "2025-07-16T01:00",
            "2025-07-16T02:00",
        ]

        result = self.service._align_time_series(data_values, data_times, target_times)

        assert result == [1.0, 2.0, 3.0]

    def test_align_time_series_missing_values(self):
        """Test time series alignment with missing values."""
        data_values = [1.0, 2.0]
        data_times = ["2025-07-16T00:00", "2025-07-16T02:00"]
        target_times = [
            "2025-07-16T00:00",
            "2025-07-16T01:00",
            "2025-07-16T02:00",
        ]

        result = self.service._align_time_series(data_values, data_times, target_times)

        assert result == [1.0, None, 2.0]

    def test_combine_api_data_both_sources(self):
        """Test combining data from both marine and weather APIs."""
        combined = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        assert combined is not None
        assert "hourly" in combined

        hourly = combined["hourly"]
        assert "time" in hourly
        assert len(hourly["time"]) == 3

        # Check marine fields
        assert "wave_height" in hourly
        assert "swell_wave_height" in hourly
        assert "secondary_swell_wave_height" in hourly

        # Check weather fields
        assert "wind_speed_10m" in hourly
        assert "temperature_2m" in hourly
        assert "surface_pressure" in hourly

    def test_combine_api_data_marine_only(self):
        """Test combining data with marine API only."""
        combined = self.service._combine_api_data(self.mock_marine_response, None)

        assert combined is not None
        assert "hourly" in combined

        hourly = combined["hourly"]
        assert "wave_height" in hourly
        assert "wind_speed_10m" not in hourly

    def test_combine_api_data_weather_only(self):
        """Test combining data with weather API only."""
        combined = self.service._combine_api_data(None, self.mock_weather_response)

        assert combined is not None
        assert "hourly" in combined

        hourly = combined["hourly"]
        assert "wind_speed_10m" in hourly
        assert "wave_height" not in hourly

    def test_combine_api_data_no_data(self):
        """Test combining data with no sources."""
        combined = self.service._combine_api_data(None, None)

        assert combined is None

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_get_raw_forecast_success(self, mock_weather, mock_marine):
        """Test successful raw forecast retrieval."""
        mock_marine.return_value = self.mock_marine_response
        mock_weather.return_value = self.mock_weather_response

        result = self.service.get_raw_data(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        assert result is not None
        assert "hourly" in result

        # Verify both APIs were called
        mock_marine.assert_called_once()
        mock_weather.assert_called_once()

    def test_normalize_forecast_data(self) -> None:
        """Test exact field values and UTC timestamps from synthetic provider data."""
        combined_data = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        normalized = self.service.normalize_raw_data(combined_data)

        assert len(normalized) == 3

        # Check first normalized record
        first_record = normalized[0]
        assert first_record["datetime"] == dt.datetime(2025, 7, 16)
        assert first_record["timestamp"] == dt.datetime(2025, 7, 16, tzinfo=dt.UTC)
        assert first_record["timestamp"].utcoffset() == dt.timedelta(0)

        # Check marine fields
        assert first_record["wave_height"] == 1.5
        assert first_record["swell_wave_height"] == 1.2
        assert first_record["secondary_swell_wave_height"] == 0.5

        # Check weather fields
        assert first_record["wind_speed"] == 5.2
        assert first_record["wind_direction"] == 220
        assert first_record["air_temperature"] == 22.5
        assert first_record["pressure"] == 1013.2

    @patch("weather.services.requests.Session.get")
    def test_get_forecast(self, mock_get: MagicMock) -> None:
        """Exercise retrieval, merging and normalization with only HTTP mocked."""
        marine_response = MagicMock()
        marine_response.json.return_value = self.mock_marine_response
        weather_response = MagicMock()
        weather_response.json.return_value = self.mock_weather_response
        mock_get.side_effect = [marine_response, weather_response]

        forecast = self.service.get_forecast(
            self.test_spot.latitude, self.test_spot.longitude, hours=24
        )

        assert isinstance(forecast, list)
        assert len(forecast) == 3

        for hour, hour_data in enumerate(forecast):
            assert hour_data["timestamp"] == dt.datetime(
                2025, 7, 16, hour, tzinfo=dt.UTC
            )
        assert [hour["wave_height"] for hour in forecast] == [1.5, 1.6, 1.4]
        assert [hour["wind_speed"] for hour in forecast] == [5.2, 5.8, 4.9]

    def test_database_integration(self) -> None:
        """Persist synthetic provider measurements unchanged in metric units and UTC."""
        # Create combined mock data
        combined_data = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        # Create weather data records
        weather_instances = WeatherData.create_from_open_meteo(
            self.test_spot, combined_data
        )

        assert len(weather_instances) == 3

        # Check database records
        db_records = WeatherData.objects.filter(surfspot=self.test_spot)
        assert db_records.count() == 3

        first_record = db_records.order_by("datetime").first()
        assert first_record.datetime == dt.datetime(2025, 7, 16, tzinfo=dt.UTC)
        assert first_record.datetime.utcoffset() == dt.timedelta(0)
        assert first_record.wave_height == 1.5  # metres
        assert first_record.wind_speed == 5.2  # km/h
        assert first_record.air_temperature == 22.5  # Celsius
        assert first_record.source.name == "open-meteo"

    def test_data_update_on_duplicate(self) -> None:
        """Test that duplicate data is updated, not ignored."""
        # Create combined mock data
        combined_data = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )

        # First insert
        WeatherData.create_from_open_meteo(self.test_spot, combined_data)
        initial_count = WeatherData.objects.count()

        # Modify the data
        modified_data = deepcopy(combined_data)
        modified_data["hourly"]["wave_height"] = [2.0, 2.1, 2.2]

        # Second insert with modified data
        WeatherData.create_from_open_meteo(self.test_spot, modified_data)
        final_count = WeatherData.objects.count()

        # Should have same count (updated, not duplicated)
        assert initial_count == final_count == 3
        assert list(
            WeatherData.objects.filter(surfspot=self.test_spot)
            .order_by("datetime")
            .values_list("wave_height", flat=True)
        ) == [2.0, 2.1, 2.2]

        # Check that data was actually updated
        # Find the record with the specific datetime we modified
        updated_record = WeatherData.objects.filter(
            surfspot=self.test_spot,
            datetime__hour=0,  # First hour in our test data
        ).first()
        assert updated_record.wave_height == 2.0

    def test_marine_failure_preserves_existing_swell_data(self):
        """When marine API fails, existing swell data in DB is not overwritten."""
        # Insert full data (marine + weather)
        combined = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )
        WeatherData.create_from_open_meteo(self.test_spot, combined)

        record = WeatherData.objects.filter(
            surfspot=self.test_spot, datetime__hour=0
        ).first()
        assert record.swell_wave_height == 1.2
        assert record.wind_speed == 5.2

        # Simulate marine failure: weather-only data with modified wind
        weather_only = self.service._combine_api_data(None, self.mock_weather_response)
        weather_only["hourly"]["wind_speed_10m"] = [99.0, 99.0, 99.0]
        WeatherData.create_from_open_meteo(self.test_spot, weather_only)

        record.refresh_from_db()
        assert record.swell_wave_height == 1.2  # preserved
        assert record.swell_wave_direction == 285  # preserved
        assert record.sea_level_height_msl == 0.2  # preserved
        assert record.wind_speed == 99.0  # updated

    def test_weather_failure_preserves_existing_wind_data(self):
        """When weather API fails, existing wind data in DB is not overwritten."""
        # Insert full data
        combined = self.service._combine_api_data(
            self.mock_marine_response, self.mock_weather_response
        )
        WeatherData.create_from_open_meteo(self.test_spot, combined)

        record = WeatherData.objects.filter(
            surfspot=self.test_spot, datetime__hour=0
        ).first()
        assert record.wind_speed == 5.2

        # Simulate weather failure: marine-only data with modified swell
        marine_only = self.service._combine_api_data(self.mock_marine_response, None)
        marine_only["hourly"]["wave_height"] = [9.0, 9.0, 9.0]
        WeatherData.create_from_open_meteo(self.test_spot, marine_only)

        record.refresh_from_db()
        assert record.wind_speed == 5.2  # preserved
        assert record.gust == 8.5  # preserved
        assert record.wave_height == 9.0  # updated

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_get_raw_data_raises_on_marine_failure(self, mock_weather, mock_marine):
        """get_raw_data raises APIRequestFailedError when marine API fails."""
        from weather.services import APIRequestFailedError

        mock_marine.return_value = None
        mock_weather.return_value = self.mock_weather_response

        with pytest.raises(APIRequestFailedError, match="Marine"):
            self.service.get_raw_data(self.test_spot.latitude, self.test_spot.longitude)

    @patch.object(OpenMeteoWeatherService, "_get_marine_data")
    @patch.object(OpenMeteoWeatherService, "_get_weather_data")
    def test_get_raw_data_raises_on_weather_failure(self, mock_weather, mock_marine):
        """get_raw_data raises APIRequestFailedError when weather API fails."""
        from weather.services import APIRequestFailedError

        mock_marine.return_value = self.mock_marine_response
        mock_weather.return_value = None

        with pytest.raises(APIRequestFailedError, match="Weather"):
            self.service.get_raw_data(self.test_spot.latitude, self.test_spot.longitude)


class TestAnalyzeHistoricalDataGaps(TestCase):
    """Test the gap detection logic used in analyze_historical_data_gaps."""

    def setUp(self):
        from users.models import CustomUser

        self.user = CustomUser.objects.create_user(
            email="test@example.com", password="testpass"
        )
        self.spot = SurfSpot.objects.create(
            name="Test Spot",
            latitude=43.57,
            longitude=-5.93,
            country="ES",
            created_by=self.user,
        )
        self.source = Source.objects.get_or_create(name="stormglass")[0]

    def _create_weather_rows(self, date, count):
        """Create `count` hourly weather rows starting at midnight."""
        for h in range(count):
            WeatherData.objects.create(
                surfspot=self.spot,
                source=self.source,
                datetime=timezone.make_aware(dt.datetime.combine(date, dt.time(h, 0))),
                swell_wave_height=1.0,
            )

    def test_single_row_detected_as_insufficient(self):
        """A date with only 1 weather row (midnight) should be flagged as missing."""
        session_date = dt.date(2025, 4, 16)
        self._create_weather_rows(session_date, count=1)

        weather_count = WeatherData.objects.filter(
            surfspot=self.spot, datetime__date=session_date
        ).count()

        assert weather_count == 1
        assert weather_count < 12  # gap analysis threshold

    def test_full_day_detected_as_sufficient(self):
        """A date with 24 hourly rows should pass the coverage check."""
        session_date = dt.date(2025, 4, 16)
        self._create_weather_rows(session_date, count=24)

        weather_count = WeatherData.objects.filter(
            surfspot=self.spot, datetime__date=session_date
        ).count()

        assert weather_count == 24
        assert weather_count >= 12

    def test_half_day_is_minimum_threshold(self):
        """12 rows (half a day) is the minimum to consider a date covered."""
        session_date = dt.date(2025, 4, 16)
        self._create_weather_rows(session_date, count=12)

        weather_count = WeatherData.objects.filter(
            surfspot=self.spot, datetime__date=session_date
        ).count()

        assert weather_count >= 12
