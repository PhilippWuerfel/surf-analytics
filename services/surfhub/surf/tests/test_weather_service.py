"""Tests for weather service — hourly weather and detail context assembly."""

import json
from datetime import timedelta

import pytest
from django.utils import timezone

from surf.services.weather import (
    get_session_detail_context,
    get_spot_check_detail_context,
)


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

    def test_session_duration_in_highlight(self, make_session, make_weather, now):
        session = make_session(dt=now, elapsed_time=timedelta(hours=1, minutes=30))
        make_weather(dt=now)
        ctx = get_session_detail_context(session)
        data = json.loads(ctx["forecast_json"])

        hl = data["highlights"][0]
        # End should be ~1.5h after start
        assert hl["endHour"] - hl["startHour"] == pytest.approx(1.5, abs=0.1)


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
