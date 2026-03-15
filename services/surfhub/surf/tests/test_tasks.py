"""Tests for task helper functions — session weather stats collection and computation."""

from datetime import timedelta

import pytest
from django.utils import timezone

from surf.tasks import _collect_session_weather_stats, _compute_stats_defaults


@pytest.mark.django_db
class TestCollectSessionWeatherStats:
    def test_sessions_with_weather(self, user, spot, make_session, make_weather, now):
        make_session(dt=now - timedelta(days=1))
        make_session(dt=now)
        make_weather(dt=now - timedelta(days=1), swell_wave_height=1.0, wind_speed=10)
        make_weather(dt=now, swell_wave_height=2.0, wind_speed=20)

        stats = _collect_session_weather_stats(spot, user)

        assert stats is not None
        assert len(stats["swell_size_mins"]) == 2
        assert len(stats["swell_size_maxs"]) == 2
        assert len(stats["wind_speed_mins"]) == 2
        assert stats["_sessions_with_data"] == 2

    def test_no_sessions_returns_none(self, user, spot):
        stats = _collect_session_weather_stats(spot, user)

        assert stats is None

    def test_sessions_without_weather_returns_none(self, user, spot, make_session, now):
        make_session(dt=now)

        stats = _collect_session_weather_stats(spot, user)

        assert stats is None


class TestComputeStatsDefaults:
    def test_computes_averages(self):
        stats = {
            "_sessions_with_data": 2,
            "swell_direction_mins": [280, 300],
            "swell_direction_maxs": [310, 320],
            "swell_size_mins": [1.0, 1.5],
            "swell_size_maxs": [2.0, 2.5],
            "swell_wave_period_mins": [8, 10],
            "swell_wave_period_maxs": [12, 14],
            "wind_direction_mins": [30, 50],
            "wind_direction_maxs": [60, 80],
            "wind_speed_mins": [10, 15],
            "wind_speed_maxs": [20, 25],
        }

        defaults = _compute_stats_defaults(stats)

        assert defaults["swell_size_avg_min"] == 1.25
        assert defaults["swell_size_avg_max"] == 2.25
        assert defaults["swell_size_true_min"] == 1.0
        assert defaults["swell_size_true_max"] == 2.5
        assert defaults["wind_speed_avg_min"] == 12.5
        assert defaults["wind_speed_true_max"] == 25

    def test_sessions_count(self):
        stats = {
            "_sessions_with_data": 3,
            "swell_direction_mins": [280],
            "swell_direction_maxs": [310],
            "swell_size_mins": [1.0],
            "swell_size_maxs": [2.0],
            "swell_wave_period_mins": [8],
            "swell_wave_period_maxs": [12],
            "wind_direction_mins": [30],
            "wind_direction_maxs": [60],
            "wind_speed_mins": [10],
            "wind_speed_maxs": [20],
        }

        defaults = _compute_stats_defaults(stats)

        assert defaults["sessions_count"] == 3
