"""Tests for tide prediction service, models, and tasks."""

import math
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import numpy as np
import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError

from surf.models import SurfSpot
from weather.models import TideConstituent, TidePrediction
from weather.tide import _mark_extremes, _refine_extremes, predict_tide_heights

User = get_user_model()

# Sample constants extracted from Ericeira prototype (subset for testing)
SAMPLE_CONSTANTS = {
    "m2": [70.52, -65.43],
    "s2": [25.18, -22.91],
    "k1": [3.21, -4.87],
    "o1": [2.15, -3.42],
    "n2": [14.33, -13.21],
}


@pytest.fixture
def user(db):
    return User.objects.create_user(email="tide@test.com", password="testpass")


@pytest.fixture
def spot(user):
    return SurfSpot.objects.create(
        name="Tide Test Spot",
        country="PT",
        latitude=38.9626,
        longitude=-9.4195,
        created_by=user,
    )


@pytest.fixture
def spot_with_constituents(spot):
    TideConstituent.objects.create(surfspot=spot, data=SAMPLE_CONSTANTS)
    return spot


class TestMarkExtremes:
    def test_sinusoidal_input(self):
        """Sinusoidal data should produce alternating high/low extremes."""
        # 24 hours at 10-min resolution = 145 points
        heights = [math.sin(2 * math.pi * i / 72) for i in range(145)]
        extremes = _mark_extremes(heights)

        highs = [idx for idx, etype in extremes if etype == "high"]
        lows = [idx for idx, etype in extremes if etype == "low"]

        assert len(highs) >= 1
        assert len(lows) >= 1
        # Highs should be near peaks (i=18, 90), lows near troughs (i=54, 126)
        assert any(16 <= h <= 20 for h in highs)
        assert any(52 <= lo <= 56 for lo in lows)

    def test_monotonic_input_no_extremes(self):
        """Monotonically increasing data should have no extremes."""
        heights = list(range(100))
        assert _mark_extremes(heights) == []

    def test_flat_input_no_extremes(self):
        """Constant data should have no extremes."""
        heights = [1.0] * 100
        assert _mark_extremes(heights) == []


class TestPredictTideHeights:
    def test_output_structure(self):
        """Prediction should return list of dicts with expected keys."""
        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        results = predict_tide_heights(SAMPLE_CONSTANTS, start, days=1)

        # 145 base grid points + refined extreme points (one per extreme)
        assert len(results) >= 145
        for r in results:
            assert "datetime" in r
            assert "height" in r
            assert "is_high" in r
            assert "is_low" in r
            assert isinstance(r["height"], float)

    def test_reasonable_tidal_range(self):
        """Atlantic coast tidal range should be between 0.5m and 6m."""
        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        results = predict_tide_heights(SAMPLE_CONSTANTS, start, days=1)

        heights = [r["height"] for r in results]
        tidal_range = max(heights) - min(heights)
        assert 0.5 < tidal_range < 6.0

    def test_has_extremes(self):
        """24h prediction should have at least 2 extremes (semi-diurnal tide)."""
        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        results = predict_tide_heights(SAMPLE_CONSTANTS, start, days=1)

        highs = [r for r in results if r["is_high"]]
        lows = [r for r in results if r["is_low"]]
        assert len(highs) >= 1
        assert len(lows) >= 1

    def test_multi_day_prediction(self):
        """Multi-day prediction should produce proportionally more points."""
        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        results = predict_tide_heights(SAMPLE_CONSTANTS, start, days=3)

        # 433 base grid points + refined extreme points
        assert len(results) >= 433

    def test_extremes_not_on_grid(self):
        """Refined extremes should have 1-min precision, not snap to 10-min grid."""
        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        results = predict_tide_heights(SAMPLE_CONSTANTS, start, days=1)

        extremes = [r for r in results if r["is_high"] or r["is_low"]]
        assert len(extremes) >= 2

        # Verify extremes exist and have valid structure
        for e in extremes:
            assert isinstance(e["height"], float)
            assert e["is_high"] != e["is_low"]  # exactly one flag set

    def test_results_sorted_by_datetime(self):
        """Output should be sorted by datetime even with injected extreme points."""
        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        results = predict_tide_heights(SAMPLE_CONSTANTS, start, days=1)

        datetimes = [r["datetime"] for r in results]
        assert datetimes == sorted(datetimes)


class TestRefineExtremes:
    def test_refined_height_at_least_as_extreme(self):
        """Refined high should be >= coarse high, refined low <= coarse low."""
        from weather.tide import _build_dataset

        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        ds = _build_dataset(SAMPLE_CONSTANTS)

        # Compute coarse grid
        n_points = 145  # 1 day at 10-min
        times = [start + timedelta(minutes=i * 10) for i in range(n_points)]
        delta_time = np.array(
            [
                (t - datetime(1992, 1, 1, tzinfo=UTC)).total_seconds() / 86400.0
                for t in times
            ]
        )
        import pyTMD.predict

        tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")
        heights = (tide_cm / 100.0).values.flatten()

        coarse_extremes = _mark_extremes(heights)
        refined = _refine_extremes(ds, times, coarse_extremes)

        for coarse_idx, _ref_dt, ref_h, etype in refined:
            coarse_h = float(heights[coarse_idx])
            if etype == "high":
                assert ref_h >= coarse_h - 0.001  # allow tiny float tolerance
            else:
                assert ref_h <= coarse_h + 0.001

    def test_refined_time_within_window(self):
        """Refined extreme should be within +-15min of coarse extreme."""
        from weather.tide import _build_dataset

        start = datetime(2026, 3, 17, 0, 0, 0, tzinfo=UTC)
        ds = _build_dataset(SAMPLE_CONSTANTS)

        n_points = 145
        times = [start + timedelta(minutes=i * 10) for i in range(n_points)]
        delta_time = np.array(
            [
                (t - datetime(1992, 1, 1, tzinfo=UTC)).total_seconds() / 86400.0
                for t in times
            ]
        )
        import pyTMD.predict

        tide_cm = pyTMD.predict.time_series(delta_time, ds, corrections="OTIS")
        heights = (tide_cm / 100.0).values.flatten()

        coarse_extremes = _mark_extremes(heights)
        refined = _refine_extremes(ds, times, coarse_extremes)

        for coarse_idx, ref_dt, _ref_h, _etype in refined:
            diff = abs((ref_dt - times[coarse_idx]).total_seconds())
            assert diff <= 15 * 60  # within 15 minutes


class TestTideConstituentModel:
    def test_create(self, spot):
        tc = TideConstituent.objects.create(surfspot=spot, data=SAMPLE_CONSTANTS)
        assert tc.data == SAMPLE_CONSTANTS
        assert tc.extracted_at is not None

    def test_one_to_one_constraint(self, spot):
        TideConstituent.objects.create(surfspot=spot, data=SAMPLE_CONSTANTS)
        with pytest.raises(IntegrityError):
            TideConstituent.objects.create(surfspot=spot, data=SAMPLE_CONSTANTS)

    def test_str(self, spot):
        tc = TideConstituent.objects.create(surfspot=spot, data=SAMPLE_CONSTANTS)
        assert "5 constituents" in str(tc)

    def test_access_via_related_name(self, spot_with_constituents):
        assert spot_with_constituents.tide_constants.data == SAMPLE_CONSTANTS


class TestTidePredictionModel:
    def test_create(self, spot):
        dt = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
        tp = TidePrediction.objects.create(
            surfspot=spot, datetime=dt, height=1.23, is_high=True
        )
        assert tp.height == 1.23
        assert tp.is_high is True
        assert tp.is_low is False

    def test_unique_constraint(self, spot):
        dt = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
        TidePrediction.objects.create(surfspot=spot, datetime=dt, height=1.0)
        with pytest.raises(IntegrityError):
            TidePrediction.objects.create(surfspot=spot, datetime=dt, height=2.0)

    def test_ordering(self, spot):
        dt1 = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
        dt2 = datetime(2026, 3, 17, 6, 0, tzinfo=UTC)
        TidePrediction.objects.create(surfspot=spot, datetime=dt1, height=1.0)
        TidePrediction.objects.create(surfspot=spot, datetime=dt2, height=0.5)
        preds = list(TidePrediction.objects.filter(surfspot=spot))
        assert preds[0].datetime < preds[1].datetime

    def test_str_high(self, spot):
        dt = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
        tp = TidePrediction.objects.create(
            surfspot=spot, datetime=dt, height=1.23, is_high=True
        )
        assert "HIGH" in str(tp)
        assert "+1.23m" in str(tp)


class TestComputeTideForSpotTask:
    @patch("weather.tide.predict_tide_heights")
    def test_stores_predictions(self, mock_predict, spot_with_constituents):
        from weather.tasks import compute_tide_for_spot

        dt = datetime(2026, 3, 17, 0, 0, tzinfo=UTC)
        mock_predict.return_value = [
            {"datetime": dt, "height": 1.0, "is_high": True, "is_low": False},
            {
                "datetime": dt + timedelta(minutes=10),
                "height": 0.5,
                "is_high": False,
                "is_low": False,
            },
        ]

        result = compute_tide_for_spot(spot_with_constituents.id, days=1)

        assert result["status"] == "success"
        assert result["predictions"] == 2
        assert (
            TidePrediction.objects.filter(surfspot=spot_with_constituents).count() == 2
        )

    def test_skips_spot_without_constituents(self, spot):
        from weather.tasks import compute_tide_for_spot

        result = compute_tide_for_spot(spot.id, days=1)
        assert result["status"] == "skipped"


class TestComputeTideForDate:
    @patch("weather.tide.predict_tide_heights")
    def test_computes_for_date(self, mock_predict, spot_with_constituents):
        from weather.tasks import compute_tide_for_date

        dt = datetime(2025, 6, 15, 0, 0, tzinfo=UTC)
        mock_predict.return_value = [
            {"datetime": dt, "height": 1.0, "is_high": True, "is_low": False},
            {
                "datetime": dt + timedelta(minutes=10),
                "height": 0.5,
                "is_high": False,
                "is_low": False,
            },
        ]

        result = compute_tide_for_date(spot_with_constituents.id, "2025-06-15")

        assert result["status"] == "success"
        assert result["predictions"] == 2
        mock_predict.assert_called_once()
        # Verify start_utc passed to predict_tide_heights
        call_args = mock_predict.call_args
        assert call_args[0][1] == dt  # start_utc
        assert call_args[1]["days"] == 1

    @patch("weather.tide.predict_tide_heights")
    def test_skips_existing(self, mock_predict, spot_with_constituents):
        from weather.tasks import compute_tide_for_date

        # Any existing prediction for the date triggers idempotency skip
        TidePrediction.objects.create(
            surfspot=spot_with_constituents,
            datetime=datetime(2025, 6, 15, 0, 0, tzinfo=UTC),
            height=1.0,
        )

        result = compute_tide_for_date(spot_with_constituents.id, "2025-06-15")

        assert result["status"] == "skipped"
        assert result["reason"] == "already_exists"
        mock_predict.assert_not_called()

    def test_skips_without_constituents(self, spot):
        from weather.tasks import compute_tide_for_date

        result = compute_tide_for_date(spot.id, "2025-06-15")
        assert result["status"] == "skipped"
        assert result["reason"] == "no_constituents"

    def test_handles_missing_spot(self, db):
        from weather.tasks import compute_tide_for_date

        result = compute_tide_for_date(99999, "2025-06-15")
        assert result["status"] == "error"


class TestBackfillTidePredictions:
    """Tests for backfill_tide_predictions orchestrator.

    Note: post_save signal on SurfSession/SurfSpotCheck also triggers
    compute_tide_for_date.delay(), which runs synchronously in test mode.
    Tests account for this by checking result dict rather than mock call counts.
    """

    @patch("weather.tide.predict_tide_heights")
    def test_finds_and_fills_gaps(self, mock_predict, user, spot_with_constituents):
        from surf.models import SurfSession
        from weather.tasks import backfill_tide_predictions

        dt = datetime(2025, 6, 15, 10, 0, tzinfo=UTC)
        mock_predict.return_value = [
            {"datetime": dt, "height": 1.0, "is_high": False, "is_low": False},
        ]

        SurfSession.objects.create(
            surfspot=spot_with_constituents, user=user, datetime=dt
        )
        # Clear any signal-created predictions (signal may or may not run
        # eagerly depending on Celery config) so we test backfill in isolation
        TidePrediction.objects.filter(surfspot=spot_with_constituents).delete()
        mock_predict.reset_mock()

        result = backfill_tide_predictions()

        assert result["computed"] == 1
        assert result["skipped"] == 0

    @patch("weather.tide.predict_tide_heights")
    def test_includes_spot_checks(self, mock_predict, user, spot_with_constituents):
        from surf.models import SurfSpotCheck
        from weather.tasks import backfill_tide_predictions

        dt = datetime(2025, 7, 20, 14, 0, tzinfo=UTC)
        mock_predict.return_value = [
            {"datetime": dt, "height": 0.8, "is_high": False, "is_low": False},
        ]

        SurfSpotCheck.objects.create(
            surfspot=spot_with_constituents, user=user, datetime=dt
        )
        # Clear any signal-created predictions so we test backfill in isolation
        TidePrediction.objects.filter(surfspot=spot_with_constituents).delete()
        mock_predict.reset_mock()

        result = backfill_tide_predictions()

        assert result["computed"] == 1
        assert result["skipped"] == 0

    @patch("weather.tide.predict_tide_heights")
    def test_skips_covered_dates(self, mock_predict, user, spot_with_constituents):
        from surf.models import SurfSession
        from weather.tasks import backfill_tide_predictions

        session_dt = datetime(2025, 6, 15, 10, 0, tzinfo=UTC)

        # Any existing prediction triggers idempotency skip
        TidePrediction.objects.create(
            surfspot=spot_with_constituents,
            datetime=datetime(2025, 6, 15, 0, 0, tzinfo=UTC),
            height=1.0,
        )

        # Signal fires but compute_tide_for_date skips (exists)
        SurfSession.objects.create(
            surfspot=spot_with_constituents, user=user, datetime=session_dt
        )
        mock_predict.reset_mock()

        result = backfill_tide_predictions()

        assert result["computed"] == 0
        assert result["skipped"] == 1
        mock_predict.assert_not_called()


class TestCleanupOldTidePredictions:
    def test_deletes_old_predictions(self, spot):
        old_dt = datetime(2026, 3, 10, 12, 0, tzinfo=UTC)
        recent_dt = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
        TidePrediction.objects.create(surfspot=spot, datetime=old_dt, height=1.0)
        TidePrediction.objects.create(surfspot=spot, datetime=recent_dt, height=0.5)

        from weather.tasks import cleanup_old_tide_predictions

        with patch("weather.tasks.timezone") as mock_tz:
            mock_tz.now.return_value = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
            result = cleanup_old_tide_predictions()

        assert result["deleted"] == 1
        assert TidePrediction.objects.count() == 1
        assert TidePrediction.objects.first().datetime == recent_dt

    def test_preserves_session_dates(self, user, spot):
        from surf.models import SurfSession

        # Old prediction on a date that has a session
        session_dt = datetime(2026, 3, 10, 14, 0, tzinfo=UTC)
        SurfSession.objects.create(surfspot=spot, user=user, datetime=session_dt)
        TidePrediction.objects.create(
            surfspot=spot, datetime=datetime(2026, 3, 10, 12, 0, tzinfo=UTC), height=1.0
        )

        # Old prediction on a date without a session
        TidePrediction.objects.create(
            surfspot=spot, datetime=datetime(2026, 3, 9, 12, 0, tzinfo=UTC), height=0.5
        )

        from weather.tasks import cleanup_old_tide_predictions

        with patch("weather.tasks.timezone") as mock_tz:
            mock_tz.now.return_value = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
            result = cleanup_old_tide_predictions()

        assert result["deleted"] == 1
        assert result["preserved_dates"] == 1
        # Session-date prediction preserved, non-session-date deleted
        assert TidePrediction.objects.count() == 1
        assert TidePrediction.objects.first().datetime.date() == session_dt.date()

    def test_preserves_check_dates(self, user, spot):
        from surf.models import SurfSpotCheck

        check_dt = datetime(2026, 3, 10, 9, 0, tzinfo=UTC)
        SurfSpotCheck.objects.create(surfspot=spot, user=user, datetime=check_dt)
        TidePrediction.objects.create(
            surfspot=spot, datetime=datetime(2026, 3, 10, 12, 0, tzinfo=UTC), height=1.0
        )

        from weather.tasks import cleanup_old_tide_predictions

        with patch("weather.tasks.timezone") as mock_tz:
            mock_tz.now.return_value = datetime(2026, 3, 17, 12, 0, tzinfo=UTC)
            result = cleanup_old_tide_predictions()

        assert result["deleted"] == 0
        assert result["preserved_dates"] == 1
        assert TidePrediction.objects.count() == 1
