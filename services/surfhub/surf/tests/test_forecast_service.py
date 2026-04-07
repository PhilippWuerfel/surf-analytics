"""Tests for forecast service — serialization, staleness, and context assembly."""

import json
from datetime import date, datetime, timedelta
from unittest.mock import MagicMock, patch
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from surf.models import UserSurfSpotPreferences
from surf.schemas import ForecastDay, ForecastHour, PreferenceRange
from surf.services.forecast import (
    _classify_tidal_strength,
    _get_spring_tidal_range,
    get_forecast_day_context,
    get_spot_detail_forecast_context,
    serialize_forecast_day,
)
from weather.sun import LocalSunTimes

_EMPTY_PREFS = PreferenceRange()


def _sun_times(sunrise_hour=6.0, sunset_hour=20.0, sunrise_label="", sunset_label=""):
    """Create a LocalSunTimes for mocking get_sun_times_local."""
    return LocalSunTimes(sunrise_hour, sunset_hour, sunrise_label, sunset_label)


def _empty_forecast_day(**kwargs):
    """Create a minimal ForecastDay for mocking serialize_forecast_day."""
    defaults = {
        "hours": [],
        "tide": [],
        "tide_extremes": [],
        "is_today": True,
        "day_label": "",
        "tz_label": "",
        "now_hour": 12,
        "now_time_label": "",
        "prefs": _EMPTY_PREFS,
        "sunrise_hour": 6,
        "sunset_hour": 20,
        "sunrise_label": "",
        "sunset_label": "",
    }
    defaults.update(kwargs)
    return ForecastDay(**defaults)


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
        prefs.weight_swell_direction = 11
        prefs.weight_swell_size = 23
        prefs.weight_swell_period = 7
        prefs.weight_wind_direction = 27
        prefs.weight_wind_speed = 23
        prefs.weight_tide = 9
        # Tide preference
        prefs.best_tide = None
        prefs.best_tide_phase_min = None
        prefs.best_tide_phase_max = None
        prefs.best_sea_level_min = None
        prefs.best_sea_level_max = None
        return prefs

    @pytest.fixture
    def spot_mock(self):
        spot = MagicMock()
        spot.latitude = 39.4158
        spot.longitude = -9.4161
        return spot

    @patch("surf.services.forecast.get_sun_times_local")
    @patch("surf.services.forecast.timezone")
    def test_basic_serialization(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = _sun_times(6.75, 18.5, "06:45", "18:30")

        forecast = [
            _make_weather_obj(dt=datetime(2026, 3, 14, h, 0, tzinfo=ZoneInfo("UTC")))
            for h in [8, 9, 10]
        ]

        result = serialize_forecast_day(
            forecast, prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert len(result.hours) == 3
        assert result.hours[0].swell_height == 1.5
        assert result.hours[0].wind_speed == 15
        assert result.sunrise_hour is not None
        assert result.sunset_hour is not None
        # pref_score injected per hour
        assert result.hours[0].pref_score is not None

    @patch("surf.services.forecast.get_sun_times_local")
    @patch("surf.services.forecast.timezone")
    def test_filters_to_target_date_only(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = _sun_times()

        forecast = [
            _make_weather_obj(dt=datetime(2026, 3, 14, 10, 0, tzinfo=ZoneInfo("UTC"))),
            _make_weather_obj(dt=datetime(2026, 3, 15, 10, 0, tzinfo=ZoneInfo("UTC"))),
        ]

        result = serialize_forecast_day(
            forecast, prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert len(result.hours) == 1

    @patch("surf.services.forecast.get_sun_times_local")
    @patch("surf.services.forecast.timezone")
    def test_prefs_included_in_output(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = _sun_times()

        result = serialize_forecast_day(
            [], prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert result.prefs.swell_dir_min == 270
        assert result.prefs.swell_dir_max == 330
        assert result.prefs.swell_size_min == 1.0

    @patch("surf.services.forecast.get_sun_times_local")
    @patch("surf.services.forecast.timezone")
    def test_empty_forecast(
        self, mock_tz, mock_sun, spot_mock, prefs, spot_tz, target_date
    ):
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = _sun_times()

        result = serialize_forecast_day(
            [], prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert result.hours == []
        assert result.sunrise_hour == 6  # default fallback
        assert result.sunset_hour == 20  # default fallback

    @patch("surf.services.forecast.get_sun_times_local")
    @patch("surf.services.forecast.timezone")
    def test_incomplete_prefs_no_scoring(
        self, mock_tz, mock_sun, spot_mock, spot_tz, target_date
    ):
        """Incomplete preferences (directions only) → pref_score=None for all hours."""
        mock_tz.now.return_value = datetime(2026, 3, 14, 12, 0, tzinfo=ZoneInfo("UTC"))
        mock_sun.return_value = _sun_times()

        incomplete_prefs = MagicMock(spec=UserSurfSpotPreferences)
        incomplete_prefs.best_swell_direction_min = 270
        incomplete_prefs.best_swell_direction_max = 330
        incomplete_prefs.best_wind_direction_min = 60
        incomplete_prefs.best_wind_direction_max = 120
        # Scalars not set
        incomplete_prefs.best_swell_size_min = None
        incomplete_prefs.best_swell_size_max = None
        incomplete_prefs.best_swell_wave_period_min = None
        incomplete_prefs.best_swell_wave_period_max = None
        incomplete_prefs.best_wind_speed_min = None
        incomplete_prefs.best_wind_speed_max = None
        incomplete_prefs.best_tide = None
        incomplete_prefs.best_tide_phase_min = None
        incomplete_prefs.best_tide_phase_max = None
        incomplete_prefs.best_sea_level_min = None
        incomplete_prefs.best_sea_level_max = None

        forecast = [
            _make_weather_obj(dt=datetime(2026, 3, 14, h, 0, tzinfo=ZoneInfo("UTC")))
            for h in [8, 9, 10]
        ]

        result = serialize_forecast_day(
            forecast, incomplete_prefs, spot_mock, spot_tz, "metric", target_date
        )

        assert len(result.hours) == 3
        assert all(h.pref_score is None for h in result.hours)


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
            "surf.services.forecast.serialize_forecast_day",
            return_value=_empty_forecast_day(),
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
            "surf.services.forecast.serialize_forecast_day",
            return_value=_empty_forecast_day(),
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
            "surf.services.forecast.serialize_forecast_day",
            return_value=_empty_forecast_day(),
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

        mock_hour = ForecastHour(hour=10, time_label="10:00")
        with patch(
            "surf.services.forecast.serialize_forecast_day",
            return_value=_empty_forecast_day(hours=[mock_hour]),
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
            "surf.services.forecast.serialize_forecast_day",
            return_value=_empty_forecast_day(),
        ):
            result = get_forecast_day_context(spot, "2026-03-14", user)

        assert result["has_data"] is False


class TestClassifyTidalStrength:
    def test_weak_tides(self):
        assert _classify_tidal_strength(0.5, 2.0) == "weak"  # ratio 0.25

    def test_moderate_tides(self):
        assert _classify_tidal_strength(1.2, 2.0) == "moderate"  # ratio 0.6

    def test_strong_tides(self):
        assert _classify_tidal_strength(1.8, 2.0) == "strong"  # ratio 0.9

    def test_boundary_weak_moderate(self):
        assert _classify_tidal_strength(1.0, 2.0) == "moderate"  # ratio 0.5

    def test_boundary_moderate_strong(self):
        assert _classify_tidal_strength(1.6, 2.0) == "strong"  # ratio 0.8

    def test_no_spring_range(self):
        assert _classify_tidal_strength(1.0, None) is None

    def test_zero_spring_range(self):
        assert _classify_tidal_strength(1.0, 0) is None


class TestGetSpringTidalRange:
    def test_computes_from_constituents(self):
        """M2 amp=100cm, S2 amp=30cm -> spring range = 2*(100+30)/100 = 2.6m."""
        spot = MagicMock()
        # Store as [real, imag] where amplitude = abs(complex(real, imag))
        # For amp=100cm, phase=0: complex(100, 0)
        # For amp=30cm, phase=0: complex(30, 0)
        spot.tide_constants.data = {
            "m2": [100.0, 0.0],
            "s2": [30.0, 0.0],
        }
        result = _get_spring_tidal_range(spot)
        assert result == pytest.approx(2.6)

    def test_with_complex_phase(self):
        """Amplitude is magnitude regardless of phase."""
        import cmath

        spot = MagicMock()
        # M2: amp=80cm, phase=45deg
        m2 = 80 * cmath.exp(-1j * 45 * cmath.pi / 180)
        # S2: amp=25cm, phase=120deg
        s2 = 25 * cmath.exp(-1j * 120 * cmath.pi / 180)
        spot.tide_constants.data = {
            "m2": [m2.real, m2.imag],
            "s2": [s2.real, s2.imag],
        }
        result = _get_spring_tidal_range(spot)
        assert result == pytest.approx(2 * (80 + 25) / 100, abs=0.01)

    def test_missing_constituents(self):
        spot = MagicMock()
        spot.tide_constants.data = {"m2": [100.0, 0.0]}  # no s2
        assert _get_spring_tidal_range(spot) is None

    def test_no_tide_constants(self):
        spot = MagicMock()
        spot.tide_constants = MagicMock()
        type(spot.tide_constants).data = property(
            lambda self: (_ for _ in ()).throw(Exception("no constants"))
        )
        assert _get_spring_tidal_range(spot) is None
