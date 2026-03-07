from datetime import date, datetime, timezone

from weather.sun import get_sun_times


class TestGetSunTimes:
    """Tests for sunrise/sunset calculation utility."""

    def test_returns_sunrise_and_sunset(self):
        result = get_sun_times(43.48, -1.56, date(2026, 6, 21))
        assert "sunrise" in result
        assert "sunset" in result
        assert isinstance(result["sunrise"], datetime)
        assert isinstance(result["sunset"], datetime)

    def test_sunrise_before_sunset(self):
        result = get_sun_times(43.48, -1.56, date(2026, 6, 21))
        assert result["sunrise"] < result["sunset"]

    def test_summer_longer_days_than_winter(self):
        summer = get_sun_times(43.48, -1.56, date(2026, 6, 21))
        winter = get_sun_times(43.48, -1.56, date(2026, 12, 21))
        summer_length = (summer["sunset"] - summer["sunrise"]).total_seconds()
        winter_length = (winter["sunset"] - winter["sunrise"]).total_seconds()
        assert summer_length > winter_length

    def test_defaults_to_today(self):
        result = get_sun_times(43.48, -1.56)
        assert result["sunrise"].date() == date.today()

    def test_utc_aware(self):
        result = get_sun_times(43.48, -1.56, date(2026, 3, 5))
        assert result["sunrise"].tzinfo is not None
        assert result["sunset"].tzinfo is not None

    def test_different_locations(self):
        """Spots at different longitudes should have different sunrise times."""
        biarritz = get_sun_times(43.48, -1.56, date(2026, 3, 5))
        sagres = get_sun_times(37.01, -8.94, date(2026, 3, 5))
        assert biarritz["sunrise"] != sagres["sunrise"]
