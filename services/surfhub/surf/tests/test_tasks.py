"""Tests for task helper functions — session weather stats collection and computation."""

from datetime import timedelta

import pytest
from django.utils import timezone

from surf.models import UserSurfSpotPreferences
from surf.services.scoring import DEFAULT_WEIGHTS
from surf.tasks import (
    _collect_session_weather_stats,
    _compute_stats_defaults,
    derive_all_preferences,
    derive_all_weights,
)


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


# ---------------------------------------------------------------------------
# derive_all_preferences
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDeriveAllPreferences:
    def test_skips_opted_out(self, user, spot, make_session, make_weather, now):
        """Prefs with auto_derive_preferences=False are skipped."""
        prefs = UserSurfSpotPreferences.for_user_spot(user, spot)
        prefs.auto_derive_preferences = False
        prefs.save()

        # Create enough sessions for derivation
        for i in range(6):
            make_session(dt=now - timedelta(days=i))
            make_weather(dt=now - timedelta(days=i))

        result = derive_all_preferences()
        assert result["updated"] == 0

    def test_derives_for_opted_in(self, user, spot, make_session, make_weather, now):
        """Prefs with auto_derive_preferences=True get ranges derived."""
        prefs = UserSurfSpotPreferences.for_user_spot(user, spot)
        assert prefs.auto_derive_preferences is True
        assert prefs.best_swell_size_min is None

        for i in range(6):
            make_session(dt=now - timedelta(days=i), surf_condition_rating=5)
            make_weather(dt=now - timedelta(days=i), swell_wave_height=1.0 + i * 0.2)

        result = derive_all_preferences()
        assert result["updated"] == 1

        prefs.refresh_from_db()
        assert prefs.best_swell_size_min is not None

    def test_skips_insufficient_data(self, user, spot, make_session, make_weather, now):
        """Spots with too few sessions are skipped."""
        UserSurfSpotPreferences.for_user_spot(user, spot)
        make_session(dt=now)
        make_weather(dt=now)

        result = derive_all_preferences()
        assert result["skipped"] == 1


# ---------------------------------------------------------------------------
# derive_all_weights
# ---------------------------------------------------------------------------


@pytest.mark.django_db
class TestDeriveAllWeights:
    def test_writes_defaults_for_opted_in(self, user, spot):
        """Opted-in prefs get DEFAULT_WEIGHTS values."""
        prefs = UserSurfSpotPreferences.for_user_spot(user, spot)
        # Manually set different weights
        prefs.weight_swell_direction = 50
        prefs.weight_swell_size = 50
        prefs.save()

        result = derive_all_weights()
        assert result["updated"] == 1

        prefs.refresh_from_db()
        assert prefs.weight_wind_direction == round(
            DEFAULT_WEIGHTS["wind_direction"] * 100
        )
        assert prefs.weight_swell_size == round(DEFAULT_WEIGHTS["swell_size"] * 100)
        assert prefs.weight_tide == round(DEFAULT_WEIGHTS["tide"] * 100)

    def test_skips_opted_out(self, user, spot):
        """Prefs with auto_derive_weights=False are not touched."""
        prefs = UserSurfSpotPreferences.for_user_spot(user, spot)
        prefs.auto_derive_weights = False
        prefs.weight_swell_direction = 99
        prefs.save()

        result = derive_all_weights()
        assert result["updated"] == 0

        prefs.refresh_from_db()
        assert prefs.weight_swell_direction == 99
