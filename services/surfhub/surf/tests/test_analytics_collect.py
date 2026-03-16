"""Tests for _collect_log_weather() and derive_spot_preferences() with spot checks."""

from datetime import timedelta

import pytest
from django.utils import timezone

from surf.services.analytics import (
    _bin_linear_by_rating,
    _collect_log_weather,
    _rating_bucket,
    derive_spot_preferences,
)


@pytest.mark.django_db
class TestCollectLogWeather:
    def test_exact_match(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert len(results) == 1
        assert results[0]["swell_wave_height"] == 1.5
        assert results[0]["swell_wave_direction"] == 300
        assert results[0]["wind_speed"] == 15
        assert results[0]["source_type"] == "session"

    def test_nearby_within_window(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now + timedelta(hours=1))

        results = _collect_log_weather(spot, user)

        assert len(results) == 1

    def test_boundary_inclusive(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now + timedelta(hours=2))

        results = _collect_log_weather(spot, user)

        assert len(results) == 1

    def test_outside_window_no_match(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now + timedelta(hours=3))

        results = _collect_log_weather(spot, user)

        assert len(results) == 0

    def test_no_sessions_returns_empty(self, user, spot, make_weather, now):
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert results == []

    def test_sessions_without_weather_returns_empty(
        self, user, spot, make_session, now
    ):
        make_session(dt=now)

        results = _collect_log_weather(spot, user)

        assert results == []

    def test_nearest_selection(self, user, spot, make_session, make_weather, now):
        make_session(dt=now)
        make_weather(dt=now - timedelta(minutes=30), swell_wave_height=1.0)
        make_weather(dt=now + timedelta(hours=1), swell_wave_height=2.0)

        results = _collect_log_weather(spot, user)

        assert len(results) == 1
        assert results[0]["swell_wave_height"] == 1.0  # closer one

    def test_favorite_flag_propagated(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, favorite=True)
        make_session(dt=now - timedelta(days=1), favorite=False)
        make_weather(dt=now)
        make_weather(dt=now - timedelta(days=1))

        results = _collect_log_weather(spot, user)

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

        results = _collect_log_weather(spot, user)

        assert len(results) == 0

    def test_spot_check_included(self, user, spot, make_spot_check, make_weather, now):
        make_spot_check(dt=now, surf_condition_rating=4)
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert len(results) == 1
        assert results[0]["source_type"] == "spot_check"
        assert results[0]["surf_condition_rating"] == 4
        assert results[0]["favorite"] is False

    def test_session_and_spot_check_both_included(
        self, user, spot, make_session, make_spot_check, make_weather, now
    ):
        make_session(dt=now)
        make_spot_check(dt=now - timedelta(days=1), surf_condition_rating=3)
        make_weather(dt=now)
        make_weather(dt=now - timedelta(days=1))

        results = _collect_log_weather(spot, user)

        assert len(results) == 2
        source_types = {r["source_type"] for r in results}
        assert source_types == {"session", "spot_check"}

    def test_session_passes_through_surf_condition_rating(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, surf_condition_rating=4)
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert results[0]["surf_condition_rating"] == 4

    def test_session_without_rating_returns_none(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now)
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert results[0]["surf_condition_rating"] is None

    def test_spot_check_without_weather_excluded(
        self, user, spot, make_spot_check, now
    ):
        make_spot_check(dt=now, surf_condition_rating=5)

        results = _collect_log_weather(spot, user)

        assert results == []


@pytest.mark.django_db
class TestDeriveSpotPreferencesWithSpotChecks:
    """Test that derive_spot_preferences correctly filters spot checks by rating."""

    def _make_entries(self, make_session, make_spot_check, make_weather, now, count):
        """Create count sessions with weather, spaced 1 day apart."""
        for i in range(count):
            dt = now - timedelta(days=i)
            make_session(dt=dt)
            make_weather(dt=dt)

    def test_sessions_only_still_works(
        self, user, spot, make_session, make_weather, now
    ):
        self._make_entries(make_session, None, make_weather, now, 5)

        result = derive_spot_preferences(spot, user)

        assert result is not None
        assert "best_swell_size_min" in result

    def test_good_spot_checks_count_toward_threshold(
        self, user, spot, make_session, make_spot_check, make_weather, now
    ):
        # 3 sessions + 2 good spot checks = 5 positive observations
        for i in range(3):
            dt = now - timedelta(days=i)
            make_session(dt=dt)
            make_weather(dt=dt)
        for i in range(3, 5):
            dt = now - timedelta(days=i)
            make_spot_check(dt=dt, surf_condition_rating=4)
            make_weather(dt=dt)

        result = derive_spot_preferences(spot, user)

        assert result is not None

    def test_bad_spot_checks_excluded_from_threshold(
        self, user, spot, make_session, make_spot_check, make_weather, now
    ):
        # 3 sessions + 2 bad spot checks = only 3 positive observations (< 5)
        for i in range(3):
            dt = now - timedelta(days=i)
            make_session(dt=dt)
            make_weather(dt=dt)
        for i in range(3, 5):
            dt = now - timedelta(days=i)
            make_spot_check(dt=dt, surf_condition_rating=2)
            make_weather(dt=dt)

        result = derive_spot_preferences(spot, user)

        assert result is None

    def test_bad_spot_checks_excluded_from_percentile_computation(
        self, user, spot, make_session, make_spot_check, make_weather, now
    ):
        # 5 sessions with swell_wave_height=1.5 (default)
        for i in range(5):
            dt = now - timedelta(days=i)
            make_session(dt=dt)
            make_weather(dt=dt)
        # 1 bad spot check with very different weather (should be excluded)
        bad_dt = now - timedelta(days=10)
        make_spot_check(dt=bad_dt, surf_condition_rating=1)
        make_weather(dt=bad_dt, swell_wave_height=10.0)

        result = derive_spot_preferences(spot, user)

        assert result is not None
        # Swell size max should NOT be influenced by the 10.0m from bad check
        assert result["best_swell_size_max"] < 3.0

    def test_sessions_with_low_condition_rating_excluded(
        self, user, spot, make_session, make_weather, now
    ):
        # 4 good sessions + 1 poorly-rated session with extreme weather
        for i in range(4):
            dt = now - timedelta(days=i)
            make_session(dt=dt, surf_condition_rating=5)
            make_weather(dt=dt)
        bad_dt = now - timedelta(days=10)
        make_session(dt=bad_dt, surf_condition_rating=2)
        make_weather(dt=bad_dt, swell_wave_height=10.0)

        result = derive_spot_preferences(spot, user)

        # Only 4 positive observations (< 5 threshold) — bad session excluded
        assert result is None

    def test_sessions_without_rating_still_positive(
        self, user, spot, make_session, make_weather, now
    ):
        # 5 sessions with no surf_condition_rating — all count as positive
        for i in range(5):
            dt = now - timedelta(days=i)
            make_session(dt=dt)  # no surf_condition_rating
            make_weather(dt=dt)

        result = derive_spot_preferences(spot, user)

        assert result is not None

    def test_sessions_with_rating_3_excluded(
        self, user, spot, make_session, make_weather, now
    ):
        # 4 good + 1 neutral (rating=3) — neutral excluded, only 4 positive
        for i in range(4):
            dt = now - timedelta(days=i)
            make_session(dt=dt, surf_condition_rating=5)
            make_weather(dt=dt)
        bad_dt = now - timedelta(days=10)
        make_session(dt=bad_dt, surf_condition_rating=3)
        make_weather(dt=bad_dt)

        result = derive_spot_preferences(spot, user)

        assert result is None

    def test_sessions_with_rating_4_included(
        self, user, spot, make_session, make_weather, now
    ):
        # 4 good (rating=5) + 1 with rating=4 — all 5 count as positive
        for i in range(4):
            dt = now - timedelta(days=i)
            make_session(dt=dt, surf_condition_rating=5)
            make_weather(dt=dt)
        dt_4 = now - timedelta(days=5)
        make_session(dt=dt_4, surf_condition_rating=4)
        make_weather(dt=dt_4)

        result = derive_spot_preferences(spot, user)

        assert result is not None


class TestRatingBucket:
    def test_good_ratings(self):
        assert _rating_bucket(5) == "good"
        assert _rating_bucket(4) == "good"

    def test_neutral_rating(self):
        assert _rating_bucket(3) == "neutral"

    def test_poor_ratings(self):
        assert _rating_bucket(2) == "poor"
        assert _rating_bucket(1) == "poor"

    def test_unrated(self):
        assert _rating_bucket(None) == "unrated"
        assert _rating_bucket(0) == "unrated"


class TestBinLinearByRating:
    def test_empty_records(self):
        centers, buckets, v_min, v_max = _bin_linear_by_rating([], "swell_wave_height")
        assert centers == []
        assert all(b == [] for b in buckets.values())

    def test_splits_by_rating(self):
        records = [
            {"swell_wave_height": 1.0, "surf_condition_rating": 5},
            {"swell_wave_height": 1.5, "surf_condition_rating": 3},
            {"swell_wave_height": 2.0, "surf_condition_rating": 1},
            {"swell_wave_height": 2.5, "surf_condition_rating": None},
        ]
        centers, buckets, _, _ = _bin_linear_by_rating(
            records, "swell_wave_height", num_bins=2
        )
        assert len(centers) == 2
        assert sum(buckets["good"]) == 1
        assert sum(buckets["neutral"]) == 1
        assert sum(buckets["poor"]) == 1
        assert sum(buckets["unrated"]) == 1

    def test_none_field_values_skipped(self):
        records = [
            {"swell_wave_height": None, "surf_condition_rating": 5},
            {"swell_wave_height": 1.0, "surf_condition_rating": 4},
        ]
        centers, buckets, _, _ = _bin_linear_by_rating(
            records, "swell_wave_height", num_bins=1
        )
        assert sum(buckets["good"]) == 1

    def test_favorites_override_rating(self):
        records = [
            {"swell_wave_height": 1.0, "surf_condition_rating": 5, "favorite": True},
            {"swell_wave_height": 1.5, "surf_condition_rating": 4, "favorite": False},
        ]
        centers, buckets, _, _ = _bin_linear_by_rating(
            records, "swell_wave_height", num_bins=1
        )
        assert sum(buckets["favorite"]) == 1
        assert sum(buckets["good"]) == 1
