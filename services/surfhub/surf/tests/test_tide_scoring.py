"""Tests for surf.services.tide_scoring — tide phase computation utilities."""

import pytest

from surf.services.tide_scoring import compute_tide_phase, interpolate_tide_height

# ---------------------------------------------------------------------------
# interpolate_tide_height
# ---------------------------------------------------------------------------


class TestInterpolateTideHeight:
    def test_empty_list(self):
        assert interpolate_tide_height(10.0, []) is None

    def test_exact_match(self):
        points = [{"hour": 5.0, "height": 1.0}, {"hour": 10.0, "height": 2.0}]
        assert interpolate_tide_height(10.0, points) == 2.0

    def test_between_points(self):
        points = [{"hour": 0.0, "height": 0.0}, {"hour": 10.0, "height": 1.0}]
        result = interpolate_tide_height(5.0, points)
        assert result == pytest.approx(0.5)

    def test_before_first_point(self):
        points = [{"hour": 5.0, "height": 1.5}, {"hour": 10.0, "height": 2.0}]
        assert interpolate_tide_height(2.0, points) == 1.5

    def test_after_last_point(self):
        points = [{"hour": 5.0, "height": 1.5}, {"hour": 10.0, "height": 2.0}]
        assert interpolate_tide_height(15.0, points) == 2.0

    def test_single_point(self):
        points = [{"hour": 6.0, "height": 1.0}]
        assert interpolate_tide_height(6.0, points) == 1.0
        assert interpolate_tide_height(3.0, points) == 1.0

    def test_quarter_interpolation(self):
        points = [{"hour": 0.0, "height": 0.0}, {"hour": 4.0, "height": 2.0}]
        result = interpolate_tide_height(1.0, points)
        assert result == pytest.approx(0.5)


# ---------------------------------------------------------------------------
# compute_tide_phase
# ---------------------------------------------------------------------------


class TestComputeTidePhase:
    def test_at_low_tide(self):
        extremes = [
            {"type": "low", "hour": 6.0, "height": -0.5},
            {"type": "high", "hour": 12.0, "height": 2.5},
        ]
        phase = compute_tide_phase(-0.5, extremes, 6.0)
        assert phase == pytest.approx(0.0)

    def test_at_high_tide(self):
        extremes = [
            {"type": "low", "hour": 6.0, "height": -0.5},
            {"type": "high", "hour": 12.0, "height": 2.5},
        ]
        phase = compute_tide_phase(2.5, extremes, 12.0)
        assert phase == pytest.approx(1.0)

    def test_midway(self):
        extremes = [
            {"type": "low", "hour": 6.0, "height": 0.0},
            {"type": "high", "hour": 12.0, "height": 2.0},
        ]
        phase = compute_tide_phase(1.0, extremes, 9.0)
        assert phase == pytest.approx(0.5)

    def test_no_extremes(self):
        assert compute_tide_phase(1.0, [], 9.0) is None

    def test_none_height(self):
        extremes = [
            {"type": "low", "hour": 6.0, "height": 0.0},
            {"type": "high", "hour": 12.0, "height": 2.0},
        ]
        assert compute_tide_phase(None, extremes, 9.0) is None

    def test_clamped_to_0_1(self):
        extremes = [
            {"type": "low", "hour": 6.0, "height": 0.0},
            {"type": "high", "hour": 12.0, "height": 2.0},
        ]
        # Height above the high tide
        phase = compute_tide_phase(3.0, extremes, 13.0)
        assert phase == 1.0
        # Height below the low tide
        phase = compute_tide_phase(-1.0, extremes, 5.0)
        assert phase == 0.0

    def test_only_lows_no_highs(self):
        extremes = [
            {"type": "low", "hour": 6.0, "height": 0.0},
            {"type": "low", "hour": 18.0, "height": 0.2},
        ]
        # No high tide → returns None
        assert compute_tide_phase(0.5, extremes, 12.0) is None

    def test_only_highs_no_lows(self):
        extremes = [
            {"type": "high", "hour": 6.0, "height": 2.0},
            {"type": "high", "hour": 18.0, "height": 1.8},
        ]
        assert compute_tide_phase(1.0, extremes, 12.0) is None

    def test_no_tidal_range_returns_half(self):
        """Equal low and high → 0.5 (no tidal variation)."""
        extremes = [
            {"type": "low", "hour": 6.0, "height": 1.0},
            {"type": "high", "hour": 12.0, "height": 1.0},
        ]
        phase = compute_tide_phase(1.0, extremes, 9.0)
        assert phase == 0.5

    def test_multiple_extremes_uses_surrounding(self):
        extremes = [
            {"type": "low", "hour": 0.0, "height": -0.5},
            {"type": "high", "hour": 6.0, "height": 2.5},
            {"type": "low", "hour": 12.0, "height": -0.3},
            {"type": "high", "hour": 18.0, "height": 2.7},
        ]
        # At hour 9.0, between high@6 and low@12
        # prev_low=low@0, prev_high=high@6, next_low=low@12, next_high=high@18
        # low=low@0(-0.5) or low@12(-0.3)? → prev_low=low@0, next_low=low@12
        # low picks prev_low@0(-0.5), high picks prev_high@6(2.5)
        # phase = (height - (-0.5)) / (2.5 - (-0.5)) = (height + 0.5) / 3.0
        phase = compute_tide_phase(1.0, extremes, 9.0)
        expected = (1.0 + 0.5) / 3.0
        assert phase == pytest.approx(expected)
