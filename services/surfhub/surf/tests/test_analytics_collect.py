"""Tests for _collect_session_weather() — the foundation for charts and preference derivation."""

from datetime import timedelta

import pytest
from django.utils import timezone

from surf.services.analytics import _collect_session_weather


@pytest.mark.django_db
class TestCollectSessionWeather:
    def test_exact_match(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now)

        results = _collect_session_weather(spot, user)

        assert len(results) == 1
        assert results[0]["swell_wave_height"] == 1.5
        assert results[0]["swell_wave_direction"] == 300
        assert results[0]["wind_speed"] == 15

    def test_nearby_within_window(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now + timedelta(hours=1))

        results = _collect_session_weather(spot, user)

        assert len(results) == 1

    def test_boundary_inclusive(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now + timedelta(hours=2))

        results = _collect_session_weather(spot, user)

        assert len(results) == 1

    def test_outside_window_no_match(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now + timedelta(hours=3))

        results = _collect_session_weather(spot, user)

        assert len(results) == 0

    def test_no_sessions_returns_empty(self, user, spot, make_weather, now):
        make_weather(dt=now)

        results = _collect_session_weather(spot, user)

        assert results == []

    def test_sessions_without_weather_returns_empty(
        self, user, spot, make_session, now
    ):
        make_session(dt=now)

        results = _collect_session_weather(spot, user)

        assert results == []

    def test_nearest_selection(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now - timedelta(minutes=30), swell_wave_height=1.0)
        make_weather(dt=now + timedelta(hours=1), swell_wave_height=2.0)

        results = _collect_session_weather(spot, user)

        assert len(results) == 1
        assert results[0]["swell_wave_height"] == 1.0  # closer one

    def test_favorite_flag_propagated(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, favorite=True)
        make_session(dt=now - timedelta(days=1), favorite=False)
        make_weather(dt=now)
        make_weather(dt=now - timedelta(days=1))

        results = _collect_session_weather(spot, user)

        favorites = {r["favorite"] for r in results}
        assert favorites == {True, False}

    def test_all_null_fields_skipped(
        self, user, spot, make_session, make_weather, now, source
    ):
        make_session(dt=now)
        # Create weather with all chart fields as None
        from weather.models import WeatherData

        WeatherData.objects.create(
            surfspot=spot,
            source=source,
            datetime=now,
            # all chart fields default to None
        )

        results = _collect_session_weather(spot, user)

        assert len(results) == 0
