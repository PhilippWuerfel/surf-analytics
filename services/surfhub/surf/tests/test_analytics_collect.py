"""Tests for _collect_log_weather(), derive_spot_preferences(), and bubble scatter."""

from datetime import timedelta

import pytest
from django.utils import timezone

from surf.services.analytics import (
    MIN_OBSERVATIONS_FOR_SUGGEST,
    _bin_linear_by_rating,
    _collect_log_weather,
    _compute_tracking_stats,
    _rating_bucket,
    derive_spot_preferences,
    get_session_condition_chart_data,
    get_suggest_threshold_context,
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


@pytest.mark.django_db
class TestSuggestThresholdContext:
    """Tests for get_suggest_threshold_context — CTA threshold counts."""

    def test_sessions_only(self, user, spot, make_session, make_weather, now):
        for i in range(3):
            dt = now - timedelta(days=i)
            make_session(dt=dt)
            make_weather(dt=dt)

        ctx = get_suggest_threshold_context(spot, user)

        assert ctx["positive_observation_count"] == 3
        assert ctx["observations_until_suggest"] == 2
        assert ctx["min_observations_for_suggest"] == MIN_OBSERVATIONS_FOR_SUGGEST

    def test_sessions_plus_good_spot_checks(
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

        ctx = get_suggest_threshold_context(spot, user)

        assert ctx["positive_observation_count"] == 5
        assert ctx["observations_until_suggest"] == 0

    def test_low_rated_spot_checks_excluded(
        self, user, spot, make_session, make_spot_check, make_weather, now
    ):
        # 3 sessions + 2 bad spot checks = only 3 positive
        for i in range(3):
            dt = now - timedelta(days=i)
            make_session(dt=dt)
            make_weather(dt=dt)
        for i in range(3, 5):
            dt = now - timedelta(days=i)
            make_spot_check(dt=dt, surf_condition_rating=2)
            make_weather(dt=dt)

        ctx = get_suggest_threshold_context(spot, user)

        assert ctx["positive_observation_count"] == 3
        assert ctx["observations_until_suggest"] == 2

    def test_empty_spot(self, user, spot):
        ctx = get_suggest_threshold_context(spot, user)

        assert ctx["positive_observation_count"] == 0
        assert ctx["observations_until_suggest"] == MIN_OBSERVATIONS_FOR_SUGGEST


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


@pytest.mark.django_db
class TestCollectLogWeatherTrackingFields:
    """Test that tracking fields are attached to session records."""

    def test_tracking_fields_present_on_session(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, total_waves=15, max_speed=8.5, longest_wave=120.0)
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert len(results) == 1
        assert results[0]["total_waves"] == 15
        assert results[0]["max_speed"] == 8.5
        assert results[0]["longest_wave"] == 120.0
        assert results[0]["surf_distance"] is None
        assert results[0]["session_time"] is None

    def test_session_time_converted_to_minutes(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, session_time=timedelta(hours=1, minutes=30))
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert results[0]["session_time"] == 90.0

    def test_spot_check_has_no_tracking_fields(
        self, user, spot, make_spot_check, make_weather, now
    ):
        make_spot_check(dt=now, surf_condition_rating=4)
        make_weather(dt=now)

        results = _collect_log_weather(spot, user)

        assert len(results) == 1
        assert "total_waves" not in results[0]


@pytest.mark.django_db
class TestBubbleScatterInChartData:
    """Test that get_session_condition_chart_data includes bubble scatter data."""

    def test_has_tracking_data_true_when_tracking_present(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, total_waves=10)
        make_weather(dt=now)

        data = get_session_condition_chart_data(spot, user)

        assert data is not None
        assert data["has_tracking_data"] is True

    def test_has_tracking_data_false_when_no_tracking(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now)  # no tracking fields set
        make_weather(dt=now)

        data = get_session_condition_chart_data(spot, user)

        assert data is not None
        assert data["has_tracking_data"] is False
        assert data["tracking_swell_bubble"] is None

    def test_bubble_scatter_structure(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, total_waves=12, max_speed=9.0, surf_condition_rating=5)
        make_weather(dt=now)

        data = get_session_condition_chart_data(spot, user)
        bubble = data["tracking_swell_bubble"]

        assert bubble is not None
        assert len(bubble["x"]) == 1
        assert len(bubble["y"]) == 1
        assert len(bubble["id"]) == 1
        assert len(bubble["rating"]) == 1
        assert len(bubble["favorite"]) == 1
        assert len(bubble["total_waves"]) == 1
        assert len(bubble["max_speed"]) == 1
        assert bubble["total_waves"][0] == 12
        assert bubble["max_speed"][0] == 9.0
        assert bubble["x_label"] == "Period (s)"
        assert bubble["y_label"] == "Height (m)"

    def test_bubble_scatter_excludes_spot_checks(
        self, user, spot, make_session, make_spot_check, make_weather, now
    ):
        make_session(dt=now, total_waves=10)
        make_spot_check(dt=now - timedelta(days=1), surf_condition_rating=4)
        make_weather(dt=now)
        make_weather(dt=now - timedelta(days=1))

        data = get_session_condition_chart_data(spot, user)
        bubble = data["tracking_swell_bubble"]

        assert bubble is not None
        assert len(bubble["x"]) == 1  # only the session

    def test_session_time_in_minutes_in_bubble(
        self, user, spot, make_session, make_weather, now
    ):
        make_session(dt=now, total_waves=5, session_time=timedelta(hours=2))
        make_weather(dt=now)

        data = get_session_condition_chart_data(spot, user)
        bubble = data["tracking_swell_bubble"]

        assert bubble["session_time"][0] == 120.0


@pytest.mark.django_db
class TestComputeTrackingStats:
    """Test _compute_tracking_stats aggregation."""

    def test_returns_none_when_no_tracking_data(self, user, spot, make_session, now):
        make_session(dt=now)  # no tracking fields

        result = _compute_tracking_stats(spot, user)

        assert result is None

    def test_returns_none_when_no_sessions(self, user, spot):
        result = _compute_tracking_stats(spot, user)

        assert result is None

    def test_median_odd_count(self, user, spot, make_session, now):
        make_session(dt=now, total_waves=5, max_speed=6.0)
        make_session(dt=now - timedelta(days=1), total_waves=15, max_speed=10.0)
        make_session(dt=now - timedelta(days=2), total_waves=10, max_speed=8.0)

        result = _compute_tracking_stats(spot, user)

        assert result is not None
        assert result["total_waves_min"] == 5
        assert result["total_waves_max"] == 15
        assert result["total_waves_median"] == 10  # middle of [5, 10, 15]
        assert result["max_speed_min"] == 6.0
        assert result["max_speed_max"] == 10.0
        assert result["max_speed_median"] == 8.0

    def test_median_even_count(self, user, spot, make_session, now):
        make_session(dt=now, total_waves=5)
        make_session(dt=now - timedelta(days=1), total_waves=15)
        make_session(dt=now - timedelta(days=2), total_waves=10)
        make_session(dt=now - timedelta(days=3), total_waves=20)

        result = _compute_tracking_stats(spot, user)

        # sorted: [5, 10, 15, 20] → median = (10 + 15) / 2 = 12.5
        assert result["total_waves_median"] == 12.5

    def test_session_time_converted_to_minutes(self, user, spot, make_session, now):
        make_session(dt=now, session_time=timedelta(hours=1))
        make_session(dt=now - timedelta(days=1), session_time=timedelta(hours=2))

        result = _compute_tracking_stats(spot, user)

        assert result["session_time_min"] == 60.0
        assert result["session_time_max"] == 120.0
        assert result["session_time_median"] == 90.0

    def test_partial_tracking_data(self, user, spot, make_session, now):
        make_session(dt=now, total_waves=10)  # only total_waves set
        make_session(dt=now - timedelta(days=1))  # no tracking data

        result = _compute_tracking_stats(spot, user)

        assert result is not None
        assert result["total_waves_min"] == 10
        assert result["total_waves_max"] == 10
        assert result["total_waves_median"] == 10
        assert result["max_speed_min"] is None
        assert result["max_speed_median"] is None
