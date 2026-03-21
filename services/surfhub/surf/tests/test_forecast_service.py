"""Tests for forecast service — serialization, staleness, and context assembly."""

import json
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from surf.models import UserSurfSpotPreferences
from surf.services.forecast import (
    get_forecast_day_context,
    get_spot_detail_forecast_context,
    serialize_forecast_day,
)


def _make_weather_obj(**kwargs):
    """Create a mock WeatherData-like object for serialize_forecast_day."""
    obj = MagicMock()
    obj.swell_wave_height = kwargs.get("swell_wave_height", 1.5)
    obj.swell_wave_direction = kwargs.get("swell_wave_direction", 300)
    obj.swell_wave_period = kwargs.get("swell_wave_period", 10)
    obj.secondary_swell_wave_height = kwargs.get("secondary_swell_wave_height", 0.5)
    obj.secondary_swell_wave_direction = kwargs.get(
        "secondary_swell_wave_direction", 180
    )
    obj.secondary_swell_wave_period = kwargs.get("secondary_swell_wave_period", 6)
    obj.wind_speed = kwargs.get("wind_speed", 15)
    obj.wind_direction = kwargs.get("wind_direction", 45)
    obj.gust = kwargs.get("gust", 20)
    obj.air_temperature = kwargs.get("air_temperature", 18)
    obj.sea_surface_temperature = kwargs.get("sea_surface_temperature", 16)
    obj.sea_level_height_msl = kwargs.get("sea_level_height_msl", 0.3)
    obj.datetime = kwargs["dt"]
    return obj


class TestSerializeForecastDay:
    @pytest.fixture
    def spot_tz(self):
        return ZoneInfo("Europe/Lisbon")

    @pytest.fixture
    def target_date(self):
        return date(2026, 3, 14)

    @pytest.fixture
    def prefs(self):
        prefs = MagicMock(spec=UserSurfSpotPreferences)
        prefs.best_swell_direction_min = 270
        prefs.best_swell_direction_max = 330
        prefs.best_swell_size_min = 1.0
        prefs.best_swell_size_max = 3.0
        prefs.best_swell_wave_period_min = 8
        prefs.best_swell_wave_period_max = 14
        prefs.best_wind_direction_min = 0
        prefs.best_wind_direction_max = 90
        prefs.best_wind_speed_min = 0
        prefs.best_wind_speed_max = 20
        # Weight fields (model defaults, stored as 0-100 percentages)
        prefs.weight_swell_direction = 12
        prefs.weight_swell_size = 25
        prefs.weight_swell_period = 8
        prefs.weight_wind_direction = 30
        prefs.weight_wind_speed = 25
        return prefs

    @pytest.fixture
    def spot_mock(self):
        spot = MagicMock()
        spot.latitude = 39.4158
        spot.longitude = -9.4161
        return spot

    @patch("surf.services.forecast.get_sun_times")
    @patch("surf.services.forecast.timezone")
    def test_basic_serialization(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = {
            "sunrise": datetime(2026, 3, 14, 6, 45, tzinfo=ZoneInfo("UTC")),
            "sunset": datetime(2026, 3, 14, 18, 30, tzinfo=ZoneInfo("UTC")),
        }

        forecast = [
            _make_weather_obj(dt=datetime(2026, 3, 14, h, 0, tzinfo=ZoneInfo("UTC")))
            for h in [8, 9, 10]
        ]

        result = serialize_forecast_day(
            forecast, prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert len(result["hours"]) == 3
        assert result["hours"][0]["swell_height"] == 1.5
        assert result["hours"][0]["wind_speed"] == 15
        assert "sunrise_hour" in result
        assert "sunset_hour" in result
        # pref_score injected per hour
        assert "pref_score" in result["hours"][0]
        assert result["hours"][0]["pref_score"] is not None

    @patch("surf.services.forecast.get_sun_times")
    @patch("surf.services.forecast.timezone")
    def test_filters_to_target_date_only(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = {"sunrise": None, "sunset": None}

        forecast = [
            _make_weather_obj(dt=datetime(2026, 3, 14, 10, 0, tzinfo=ZoneInfo("UTC"))),
            _make_weather_obj(dt=datetime(2026, 3, 15, 10, 0, tzinfo=ZoneInfo("UTC"))),
        ]

        result = serialize_forecast_day(
            forecast, prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert len(result["hours"]) == 1

    @patch("surf.services.forecast.get_sun_times")
    @patch("surf.services.forecast.timezone")
    def test_prefs_included_in_output(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = {"sunrise": None, "sunset": None}

        result = serialize_forecast_day(
            [], prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert result["prefs"]["swell_dir_min"] == 270
        assert result["prefs"]["swell_dir_max"] == 330
        assert result["prefs"]["swell_size_min"] == 1.0

    @patch("surf.services.forecast.get_sun_times")
    @patch("surf.services.forecast.timezone")
    def test_empty_forecast(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = {"sunrise": None, "sunset": None}

        result = serialize_forecast_day(
            [], prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert result["hours"] == []
        assert result["sunrise_hour"] == 6  # default fallback
        assert result["sunset_hour"] == 20  # default fallback


@pytest.mark.django_db
class TestGetSpotDetailForecastContext:
    @patch("surf.services.forecast.fetch_forecast_for_spot")
    @patch("surf.services.forecast.weather_service_manager")
    @patch("surf.services.forecast.get_spot_timezone")
    def test_fresh_forecast_no_fetch(self, mock_tz, mock_wsm, mock_task, user, spot):
        mock_tz.return_value = ZoneInfo("Europe/Lisbon")
        mock_wsm.get_forecast_from_db.return_value = [MagicMock() for _ in range(24)]
        spot.last_forecast_update = timezone.now() - timedelta(minutes=30)
        spot.save()

        with patch(
            "surf.services.forecast.serialize_forecast_day", return_value={"hours": []}
        ):
            result = get_spot_detail_forecast_context(spot, user)

        mock_task.delay.assert_not_called()
        assert result["is_stale"] is False

    @patch("surf.services.forecast.fetch_forecast_for_spot")
    @patch("surf.services.forecast.weather_service_manager")
    @patch("surf.services.forecast.get_spot_timezone")
    def test_stale_forecast_triggers_fetch(
        self, mock_tz, mock_wsm, mock_task, user, spot
    ):
        mock_tz.return_value = ZoneInfo("Europe/Lisbon")
        mock_wsm.get_forecast_from_db.return_value = [MagicMock() for _ in range(24)]
        spot.last_forecast_update = timezone.now() - timedelta(hours=5)
        spot.save()

        with patch(
            "surf.services.forecast.serialize_forecast_day", return_value={"hours": []}
        ):
            result = get_spot_detail_forecast_context(spot, user)

        mock_task.delay.assert_called_once()
        assert result["is_stale"] is True

    @patch("surf.services.forecast.fetch_forecast_for_spot")
    @patch("surf.services.forecast.weather_service_manager")
    @patch("surf.services.forecast.get_spot_timezone")
    def test_never_updated_triggers_fetch(
        self, mock_tz, mock_wsm, mock_task, user, spot
    ):
        mock_tz.return_value = ZoneInfo("Europe/Lisbon")
        mock_wsm.get_forecast_from_db.return_value = []
        spot.last_forecast_update = None
        spot.save()

        with patch(
            "surf.services.forecast.serialize_forecast_day", return_value={"hours": []}
        ):
            result = get_spot_detail_forecast_context(spot, user)

        mock_task.delay.assert_called_once()
        assert result["is_stale"] is True


@pytest.mark.django_db
class TestGetForecastDayContext:
    @patch("surf.services.forecast.weather_service_manager")
    @patch("surf.services.forecast.get_spot_timezone")
    def test_valid_day_returns_data(self, mock_tz, mock_wsm, user, spot):
        mock_tz.return_value = ZoneInfo("Europe/Lisbon")
        mock_wsm.get_forecast_from_db.return_value = [MagicMock()]

        with patch(
            "surf.services.forecast.serialize_forecast_day",
            return_value={"hours": [{"hour": 10}]},
        ):
            result = get_forecast_day_context(spot, "2026-03-14", user)

        assert result["has_data"] is True
        data = json.loads(result["forecast_json"])
        assert data["hours"][0]["hour"] == 10

    @patch("surf.services.forecast.weather_service_manager")
    @patch("surf.services.forecast.get_spot_timezone")
    def test_no_data_returns_empty(self, mock_tz, mock_wsm, user, spot):
        mock_tz.return_value = ZoneInfo("Europe/Lisbon")
        mock_wsm.get_forecast_from_db.return_value = []

        with patch(
            "surf.services.forecast.serialize_forecast_day", return_value={"hours": []}
        ):
            result = get_forecast_day_context(spot, "2026-03-14", user)

        assert result["has_data"] is False
