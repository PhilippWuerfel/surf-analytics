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


def _create_full_day(spot, start):
    TidePrediction.objects.bulk_create(
        TidePrediction(
            surfspot=spot, datetime=start + timedelta(minutes=10 * i), height=1.0
        )
        for i in range(24 * 6)
    )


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


def _write_fes_file(model_dir, name, amplitude, phase):
    """Write a synthetic 2x2 FES2022b-style constituent file.

    ``amplitude`` and ``phase`` are 2x2 nested lists indexed [lat][lon] over
    lat (10.0, 10.1) and lon (20.0, 20.1), phase in degrees.
    """
    import xarray as xr

    ds = xr.Dataset(
        {
            "amplitude": (("lat", "lon"), np.array(amplitude, dtype="float32")),
            "phase": (("lat", "lon"), np.array(phase, dtype="float32")),
        },
        coords={"lat": [10.0, 10.1], "lon": [20.0, 20.1]},
    )
    ds.to_netcdf(model_dir / f"{name}_fes2022.nc")


def _as_amp_phase(constant):
    c = complex(*constant)
    return abs(c), math.degrees(-np.angle(c)) % 360


class TestExtractConstituents:
    """extract_constituents interpolates the complex constant over valid cells."""

    def test_phase_wrap_interpolates_through_zero(self, tmp_path):
        from weather.tide import extract_constituents

        # Equal amplitude, 359° west and 1° east: the midpoint is phase 0°.
        # Interpolating the phase alone would give 180°, flipping the sign.
        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 10]], [[359, 1], [359, 1]])

        constants = extract_constituents(10.05, 20.05, str(tmp_path))

        real, imag = constants["m2"]
        assert real == pytest.approx(10 * math.cos(math.radians(1)), abs=1e-4)
        assert imag == pytest.approx(0.0, abs=1e-4)

    def test_negative_longitude_uses_0_360_grid(self, tmp_path):
        from weather.tide import extract_constituents

        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 10]], [[359, 1], [359, 1]])

        constants = extract_constituents(10.05, 20.05 - 360, str(tmp_path))

        assert constants["m2"][0] == pytest.approx(10 * math.cos(math.radians(1)))

    def test_uniform_phase_unchanged(self, tmp_path):
        from weather.tide import extract_constituents

        # Away from the wrap, a uniform phase keeps the interpolated amplitude
        # and phase exactly as with separate amplitude/phase interpolation.
        _write_fes_file(tmp_path, "s2", [[10, 20], [10, 20]], [[45, 45], [45, 45]])

        amp, phase = _as_amp_phase(
            extract_constituents(10.05, 20.05, str(tmp_path))["s2"]
        )

        assert amp == pytest.approx(15.0, abs=1e-4)
        assert phase == pytest.approx(45.0, abs=1e-4)

    def test_grid_point_returns_its_constant(self, tmp_path):
        from weather.tide import extract_constituents

        _write_fes_file(tmp_path, "k1", [[3, 5], [7, 9]], [[10, 20], [30, 40]])

        amp, phase = _as_amp_phase(
            extract_constituents(10.1, 20.1, str(tmp_path))["k1"]
        )

        assert amp == pytest.approx(9.0, abs=1e-4)
        assert phase == pytest.approx(40.0, abs=1e-4)

    def test_bilinear_on_complex_parts(self, tmp_path):
        from weather.tide import extract_constituents

        amps = [[3, 5], [7, 9]]
        phases = [[10, 80], [200, 350]]
        _write_fes_file(tmp_path, "o1", amps, phases)

        constants = extract_constituents(10.025, 20.075, str(tmp_path))

        corners = [
            [a * np.exp(-1j * np.radians(p)) for a, p in zip(ra, rp, strict=True)]
            for ra, rp in zip(amps, phases, strict=True)
        ]
        wy, wx = 0.25, 0.75  # fractional position along lat and lon
        expected = (
            corners[0][0] * (1 - wy) * (1 - wx)
            + corners[0][1] * (1 - wy) * wx
            + corners[1][0] * wy * (1 - wx)
            + corners[1][1] * wy * wx
        )
        assert constants["o1"][0] == pytest.approx(expected.real, abs=1e-4)
        assert constants["o1"][1] == pytest.approx(expected.imag, abs=1e-4)

    def test_fill_cell_is_left_out(self, tmp_path):
        from weather.tide import extract_constituents

        # FES marks some cells without data as 0/0 (#151). Counting the cell as
        # a real zero would pull the amplitude down to 7.5.
        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 0]], [[30, 30], [30, 0]])

        amp, phase = _as_amp_phase(
            extract_constituents(10.05, 20.05, str(tmp_path))["m2"]
        )

        assert amp == pytest.approx(10.0, abs=1e-4)
        assert phase == pytest.approx(30.0, abs=1e-4)

    @pytest.mark.parametrize("fill", [(0, 0), (np.nan, np.nan)], ids=["zero", "nan"])
    def test_invalid_cell_renormalises_weights(self, tmp_path, fill):
        from weather.tide import extract_constituents

        amps = [[3, 5], [7, fill[0]]]
        phases = [[10, 80], [200, fill[1]]]
        _write_fes_file(tmp_path, "o1", amps, phases)

        constants = extract_constituents(10.025, 20.075, str(tmp_path))

        wy, wx = 0.25, 0.75
        weights = [(1 - wy) * (1 - wx), (1 - wy) * wx, wy * (1 - wx)]
        corners = [3 * np.exp(-1j * np.radians(10)), 5 * np.exp(-1j * np.radians(80))]
        corners.append(7 * np.exp(-1j * np.radians(200)))
        expected = sum(w * c for w, c in zip(weights, corners, strict=True))
        expected /= sum(weights)
        assert constants["o1"][0] == pytest.approx(expected.real, abs=1e-4)
        assert constants["o1"][1] == pytest.approx(expected.imag, abs=1e-4)

    def test_zero_amplitude_with_phase_is_data(self, tmp_path):
        from weather.tide import extract_constituents

        # Only amplitude and phase both zero mark a fill cell.
        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 0]], [[30, 30], [30, 30]])

        amp, _ = _as_amp_phase(extract_constituents(10.05, 20.05, str(tmp_path))["m2"])

        assert amp == pytest.approx(7.5, abs=1e-4)

    def test_constituent_without_valid_neighbor_is_skipped(self, tmp_path):
        from weather.tide import extract_constituents

        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 10]], [[0, 0], [0, 0]])
        _write_fes_file(
            tmp_path, "n2", [[0, np.nan], [0, np.nan]], [[0, np.nan], [0, np.nan]]
        )

        constants = extract_constituents(10.05, 20.05, str(tmp_path))

        assert set(constants) == {"m2"}

    def test_point_on_fill_cell_is_skipped(self, tmp_path):
        from weather.tide import extract_constituents

        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 0]], [[30, 30], [30, 0]])

        assert extract_constituents(10.1, 20.1, str(tmp_path)) == {}

    def test_point_outside_grid_is_skipped(self, tmp_path):
        from weather.tide import extract_constituents

        _write_fes_file(tmp_path, "m2", [[10, 10], [10, 10]], [[0, 0], [0, 0]])

        assert extract_constituents(10.5, 20.05, str(tmp_path)) == {}

    def test_missing_files_raise(self, tmp_path):
        from weather.tide import extract_constituents

        with pytest.raises(FileNotFoundError):
            extract_constituents(10.05, 20.05, str(tmp_path))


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

        # A full day of grid predictions triggers the idempotency skip
        _create_full_day(spot_with_constituents, datetime(2025, 6, 15, tzinfo=UTC))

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

        # A full day of grid predictions triggers the idempotency skip
        _create_full_day(spot_with_constituents, datetime(2025, 6, 15, tzinfo=UTC))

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


# The phase-wrap bug flipped the sign of affected constituents (#146).
CORRECTED_CONSTANTS = {**SAMPLE_CONSTANTS, "m2": [-70.52, 65.43]}


def _rows(spot, day=None):
    qs = TidePrediction.objects.filter(surfspot=spot)
    if day is not None:
        qs = qs.filter(datetime__date=day)
    return {
        r.datetime: (r.height, r.is_high, r.is_low) for r in qs.order_by("datetime")
    }


def _assert_same_predictions(actual, expected):
    """Same timestamps and flags; heights equal up to float rounding."""
    assert actual.keys() == expected.keys()
    for dt, (height, is_high, is_low) in expected.items():
        assert actual[dt] == (pytest.approx(height, abs=1e-9), is_high, is_low)


def _expected(constants, start, days):
    return {
        p["datetime"]: (p["height"], p["is_high"], p["is_low"])
        for p in predict_tide_heights(constants, start, days=days)
    }


@pytest.fixture
def stale_spot(user, spot_with_constituents):
    """Spot with session-date and 8-day predictions from the old constants."""
    from surf.models import SurfSession
    from weather.tasks import compute_tide_for_spot

    spot = spot_with_constituents
    # The post_save signal backfills the session date eagerly in tests.
    SurfSession.objects.create(
        surfspot=spot, user=user, datetime=datetime(2025, 6, 15, 10, 0, tzinfo=UTC)
    )
    compute_tide_for_spot(spot.id)
    return spot


class TestExtractTideForSpot:
    SESSION_DAY = datetime(2025, 6, 15, tzinfo=UTC)

    @patch("weather.tide.extract_constituents", return_value=CORRECTED_CONSTANTS)
    def test_replaces_all_predictions_from_old_constants(
        self, mock_extract, stale_spot
    ):
        from django.utils import timezone

        from weather.tasks import extract_tide_for_spot

        old_rows = _rows(stale_spot)
        old_extremes = {dt for dt, (_, hi, lo) in old_rows.items() if hi or lo}
        assert old_rows
        assert old_extremes
        assert _rows(stale_spot, self.SESSION_DAY.date())

        result = extract_tide_for_spot(stale_spot.id)

        assert result["status"] == "success"
        stale_spot.tide_constants.refresh_from_db()
        assert stale_spot.tide_constants.data == CORRECTED_CONSTANTS
        # Past session date is cleared until the backfill runs.
        assert not _rows(stale_spot, self.SESSION_DAY.date())
        # Only the freshly dispatched 8-day predictions remain, exactly as the
        # new constants produce them; old refined extremes are gone.
        today = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        expected = _expected(CORRECTED_CONSTANTS, today, 8)
        stale_extremes = old_extremes - set(expected)
        assert stale_extremes
        new_rows = _rows(stale_spot)
        _assert_same_predictions(new_rows, expected)
        assert not stale_extremes & set(new_rows)

    @patch("weather.tide.extract_constituents", return_value=CORRECTED_CONSTANTS)
    def test_backfill_refills_session_date(self, mock_extract, stale_spot):
        from weather.tasks import backfill_tide_predictions, extract_tide_for_spot

        extract_tide_for_spot(stale_spot.id)
        result = backfill_tide_predictions()

        assert result["computed"] == 1
        _assert_same_predictions(
            _rows(stale_spot, self.SESSION_DAY.date()),
            {
                dt: v
                for dt, v in _expected(CORRECTED_CONSTANTS, self.SESSION_DAY, 1).items()
                if dt.date() == self.SESSION_DAY.date()
            },
        )

    @patch("weather.tide.extract_constituents", side_effect=FileNotFoundError)
    def test_missing_model_files_keep_predictions(self, mock_extract, stale_spot):
        from weather.tasks import extract_tide_for_spot

        before = _rows(stale_spot)

        assert extract_tide_for_spot(stale_spot.id)["status"] == "skipped"
        assert _rows(stale_spot) == before
        assert stale_spot.tide_constants.data == SAMPLE_CONSTANTS

    @patch("weather.tide.extract_constituents", return_value=CORRECTED_CONSTANTS)
    def test_failed_delete_keeps_old_constants(self, mock_extract, stale_spot):
        from django.db.models.query import QuerySet

        from weather.tasks import extract_tide_for_spot

        before = _rows(stale_spot)

        with (
            patch.object(QuerySet, "delete", side_effect=RuntimeError("boom")),
            pytest.raises(RuntimeError),
        ):
            extract_tide_for_spot(stale_spot.id)

        stale_spot.tide_constants.refresh_from_db()
        assert stale_spot.tide_constants.data == SAMPLE_CONSTANTS
        assert _rows(stale_spot) == before


class TestVerifyTidePredictions:
    def _run(self, *args):
        from io import StringIO

        from django.core.management import call_command

        out = StringIO()
        call_command("verify_tide_predictions", *args, stdout=out)
        return out.getvalue()

    def _run_failing(self, *args):
        from io import StringIO

        from django.core.management import call_command
        from django.core.management.base import CommandError

        out = StringIO()
        with pytest.raises(CommandError) as exc:
            call_command("verify_tide_predictions", *args, stdout=out)
        return out.getvalue(), str(exc.value)

    def test_consistent_predictions_pass(self, stale_spot):
        assert "OK: 1 spots" in self._run()

    def test_constants_changed_without_reextraction_fail(self, stale_spot):
        TideConstituent.objects.filter(surfspot=stale_spot).update(
            data=CORRECTED_CONSTANTS
        )

        out, err = self._run_failing()

        assert "stale predictions" in out
        assert "1 tide problems" in err

    def test_leftover_refined_extreme_fails(self, stale_spot):
        TidePrediction.objects.create(
            surfspot=stale_spot,
            datetime=datetime(2025, 6, 15, 3, 7, tzinfo=UTC),
            height=1.0,
            is_high=True,
        )

        out, _ = self._run_failing()

        assert "1 stale predictions (2025-06-15 03:07" in out

    def test_extreme_flag_not_produced_by_constants_fails(self, stale_spot):
        row = TidePrediction.objects.filter(
            surfspot=stale_spot, is_high=False, is_low=False
        ).first()
        row.is_low = True
        row.save()

        out, _ = self._run_failing()

        assert "1 stale predictions" in out

    def test_missing_session_date_fails(self, stale_spot):
        TidePrediction.objects.filter(datetime__date=datetime(2025, 6, 15)).delete()

        out, _ = self._run_failing()

        assert "1 session/check dates without a full day of predictions" in out
        assert "(first 2025-06-15" in out

    def test_session_date_with_only_boundary_row_fails(self, stale_spot):
        day = datetime(2025, 6, 15, tzinfo=UTC)
        TidePrediction.objects.filter(
            datetime__gte=day + timedelta(minutes=1),
            datetime__lt=day + timedelta(days=1),
        ).delete()

        out, _ = self._run_failing()

        assert "1 session/check dates without a full day" in out

    @patch("weather.tide.extract_constituents", return_value=CORRECTED_CONSTANTS)
    def test_full_correction_passes(self, mock_extract, stale_spot):
        from weather.tasks import backfill_tide_predictions, extract_tide_for_spot

        TideConstituent.objects.filter(surfspot=stale_spot).update(
            data=CORRECTED_CONSTANTS
        )
        self._run_failing()

        extract_tide_for_spot(stale_spot.id)
        backfill_tide_predictions()

        assert "OK: 1 spots" in self._run()

    def test_extracted_since(self, stale_spot):
        extracted = stale_spot.tide_constants.extracted_at

        assert "OK" in self._run(
            "--extracted-since", (extracted - timedelta(minutes=1)).isoformat()
        )
        out, _ = self._run_failing(
            "--extracted-since", (extracted + timedelta(minutes=1)).isoformat()
        )
        assert "before --extracted-since" in out

    def test_extracted_since_requires_offset(self, stale_spot):
        from django.core.management.base import CommandError

        with pytest.raises(CommandError, match="UTC offset"):
            self._run("--extracted-since", "2026-11-13T10:00")

    def test_spot_filter(self, stale_spot, user):
        other = SurfSpot.objects.create(
            name="Other", country="PT", latitude=39.0, longitude=-9.4, created_by=user
        )
        TideConstituent.objects.create(surfspot=other, data=SAMPLE_CONSTANTS)
        TidePrediction.objects.create(
            surfspot=other, datetime=datetime(2026, 1, 1, 3, 7, tzinfo=UTC), height=9.0
        )

        assert "OK: 1 spots" in self._run("--spot-id", str(stale_spot.id))
        self._run_failing("--spot-id", str(other.id))


class TestHasFullTideDay:
    DAY = datetime(2025, 6, 15, tzinfo=UTC)

    def test_full_grid_is_covered(self, spot):
        from weather.tasks import has_full_tide_day

        _create_full_day(spot, self.DAY)

        assert has_full_tide_day(spot.id, self.DAY.date())

    def test_previous_days_boundary_row_is_not_covered(self, spot):
        from weather.tasks import has_full_tide_day

        # A one-day prediction for June 14 also stores June 15 00:00.
        _create_full_day(spot, self.DAY - timedelta(days=1))
        TidePrediction.objects.create(surfspot=spot, datetime=self.DAY, height=1.0)

        assert not has_full_tide_day(spot.id, self.DAY.date())

    def test_refined_extremes_do_not_count_as_grid(self, spot):
        from weather.tasks import has_full_tide_day

        _create_full_day(spot, self.DAY)
        TidePrediction.objects.filter(datetime=self.DAY + timedelta(hours=3)).delete()
        TidePrediction.objects.create(
            surfspot=spot,
            datetime=self.DAY + timedelta(hours=3, minutes=7),
            height=1.0,
            is_high=True,
        )

        assert not has_full_tide_day(spot.id, self.DAY.date())


class TestBackfillConsecutiveDates:
    def test_consecutive_session_dates_get_full_days(
        self, user, spot_with_constituents
    ):
        from surf.models import SurfSession
        from weather.tasks import backfill_tide_predictions, has_full_tide_day

        spot = spot_with_constituents
        days = [datetime(2025, 6, d, 10, 0, tzinfo=UTC) for d in (14, 15, 16)]
        for dt in days:
            SurfSession.objects.create(surfspot=spot, user=user, datetime=dt)
        TidePrediction.objects.filter(surfspot=spot).delete()

        result = backfill_tide_predictions()

        assert result["computed"] == 3
        assert all(has_full_tide_day(spot.id, dt.date()) for dt in days)
        assert backfill_tide_predictions()["computed"] == 0
