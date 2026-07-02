"""Tests for weather service — hourly weather and detail context assembly."""

import json
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from django.utils import timezone

from surf.services.weather import (
    get_hourly_weather,
    get_session_detail_context,
    get_spot_check_detail_context,
)


@pytest.mark.django_db
class TestGetHourlyWeather:
    def test_closest_returned_as_session_weather(self, spot, make_weather, now):
        make_weather(dt=now - timedelta(hours=1), swell_wave_height=1.0)
        make_weather(dt=now, swell_wave_height=2.0)
        make_weather(dt=now + timedelta(hours=1), swell_wave_height=3.0)

        closest, hourly = get_hourly_weather(spot, now)

        assert closest is not None
        assert closest["primary_swell"]["height"] == 2.0
        assert len(hourly) == 3

    def test_no_weather_returns_none_and_empty(self, spot, now):
        closest, hourly = get_hourly_weather(spot, now)

        assert closest is None
        assert hourly == []

    def test_is_session_time_marking(self, spot, make_weather, now):
        # Create weather at: now-1h, now, now+1h, now+2h, now+3h
        for offset in [-1, 0, 1, 2, 3]:
            make_weather(dt=now + timedelta(hours=offset))

        _, hourly = get_hourly_weather(spot, now, duration_hours=2)

        times = {h["datetime"]: h["is_session_time"] for h in hourly}
        assert times[now - timedelta(hours=1)] is False  # before session
        assert times[now] is True  # session start
        assert times[now + timedelta(hours=1)] is True  # mid-session
        assert times[now + timedelta(hours=2)] is True  # session end
        assert times[now + timedelta(hours=3)] is False  # after session

    def test_duration_capped_at_5h_total(self, spot, make_weather, now):
        # Create weather spanning a wide range
        for offset in range(-2, 12):
            make_weather(dt=now + timedelta(hours=offset))

        _, hourly = get_hourly_weather(spot, now, duration_hours=10)

        # Window: 1h before + 3h (capped) + 1h after = 5h
        datetimes = [h["datetime"] for h in hourly]
        assert min(datetimes) >= now - timedelta(hours=1)
        assert max(datetimes) <= now + timedelta(hours=4)

    def test_dict_structure(self, spot, make_weather, now):
        make_weather(dt=now)

        closest, hourly = get_hourly_weather(spot, now)

        assert "primary_swell" in closest
        assert "secondary_swell" in closest
        assert "wind" in closest
        assert "sea_level" in closest
        assert "temperature" in closest
        assert "is_session_time" in closest
        assert "height" in closest["primary_swell"]
        assert "direction" in closest["primary_swell"]
        assert "period" in closest["primary_swell"]

    def test_zero_duration_window(self, spot, make_weather, now):
        make_weather(dt=now - timedelta(hours=1))
        make_weather(dt=now)
        make_weather(dt=now + timedelta(hours=1))
        # Outside 1h window
        make_weather(dt=now + timedelta(hours=2))

        _, hourly = get_hourly_weather(spot, now, duration_hours=0)

        assert len(hourly) == 3  # -1h, 0, +1h (not +2h)


@pytest.mark.django_db
class TestSessionDetailContext:
    def test_returns_expected_keys(self, make_session):
        session = make_session()
        ctx = get_session_detail_context(session)

        assert "session" in ctx
        assert "forecast_json" in ctx
        assert "has_data" in ctx
        assert "spot_tz" in ctx

    def test_session_in_context(self, make_session):
        session = make_session()
        ctx = get_session_detail_context(session)
        assert ctx["session"] == session

    def test_forecast_json_contains_highlights(self, make_session, make_weather, now):
        session = make_session(dt=now)
        for hour in range(24):
            make_weather(dt=now.replace(hour=hour, minute=0))

        ctx = get_session_detail_context(session)
        data = json.loads(ctx["forecast_json"])

        assert "highlights" in data
        assert len(data["highlights"]) == 1
        hl = data["highlights"][0]
        assert "startHour" in hl
        assert "endHour" in hl
        assert hl["endHour"] is not None  # sessions have a range
        assert hl["color"] == "#ef4444"

    def test_has_data_false_when_no_weather(self, make_session):
        session = make_session()
        ctx = get_session_detail_context(session)
        assert ctx["has_data"] is False

    def test_has_data_true_with_weather(self, make_session, make_weather, now):
        session = make_session(dt=now)
        make_weather(dt=now)
        ctx = get_session_detail_context(session)
        assert ctx["has_data"] is True

    def test_session_duration_in_highlight(self, make_session, make_weather):
        session_dt = datetime(2026, 7, 1, 12, 0, tzinfo=ZoneInfo("UTC"))
        session = make_session(
            dt=session_dt, elapsed_time=timedelta(hours=1, minutes=30)
        )
        make_weather(dt=session_dt)
        ctx = get_session_detail_context(session)
        data = json.loads(ctx["forecast_json"])

        hl = data["highlights"][0]
        assert hl["endHour"] - hl["startHour"] == pytest.approx(1.5, abs=0.1)

    def test_session_highlight_is_clipped_to_rendered_day_across_midnight(
        self, make_session, make_weather
    ):
        session_dt = datetime(2026, 7, 1, 22, 0, tzinfo=ZoneInfo("UTC"))
        session = make_session(
            dt=session_dt, elapsed_time=timedelta(hours=1, minutes=30)
        )
        make_weather(dt=session_dt)
        ctx = get_session_detail_context(session)
        data = json.loads(ctx["forecast_json"])

        hl = data["highlights"][0]
        assert hl["startHour"] == 23
        assert hl["endHour"] == 24
        assert hl["endHour"] - hl["startHour"] == pytest.approx(1.0, abs=0.1)


@pytest.mark.django_db
class TestSpotCheckDetailContext:
    def test_returns_expected_keys(self, make_spot_check):
        check = make_spot_check()
        ctx = get_spot_check_detail_context(check)

        assert "spot_check" in ctx
        assert "forecast_json" in ctx
        assert "has_data" in ctx
        assert "spot_tz" in ctx

    def test_spot_check_in_context(self, make_spot_check):
        check = make_spot_check()
        ctx = get_spot_check_detail_context(check)
        assert ctx["spot_check"] == check

    def test_highlight_is_point_marker(self, make_spot_check, make_weather, now):
        check = make_spot_check(dt=now)
        make_weather(dt=now)
        ctx = get_spot_check_detail_context(check)
        data = json.loads(ctx["forecast_json"])

        assert len(data["highlights"]) == 1
        hl = data["highlights"][0]
        assert hl["endHour"] is None  # spot checks are point markers
        assert hl["color"] == "#ef4444"
