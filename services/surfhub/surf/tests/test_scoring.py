"""Tests for surf.services.scoring — preference scoring functions."""

import math
from unittest.mock import MagicMock

import pytest

from surf.services.scoring import (
    DEFAULT_DIRECTION_SIGMA,
    DEFAULT_WEIGHTS,
    SURFABILITY_GATES,
    _angular_distance,
    _distance_to_range,
    direction_score,
    get_missing_dimensions,
    has_complete_preferences,
    preference_score,
    preference_score_breakdown,
    range_score,
)

# ---------------------------------------------------------------------------
# Primitives
# ---------------------------------------------------------------------------


class TestAngularDistance:
    def test_same_bearing(self):
        assert _angular_distance(90, 90) == 0.0

    def test_opposite_bearings(self):
        assert _angular_distance(0, 180) == 180.0

    def test_short_way_around(self):
        assert _angular_distance(10, 350) == 20.0

    def test_symmetric(self):
        assert _angular_distance(30, 100) == _angular_distance(100, 30)


class TestDistanceToRange:
    def test_inside_normal_range(self):
        assert _distance_to_range(300, 270, 330) == 0.0

    def test_outside_normal_range(self):
        assert _distance_to_range(200, 270, 330) == pytest.approx(70.0)

    def test_wrapping_range_inside(self):
        assert _distance_to_range(10, 340, 20) == 0.0

    def test_wrapping_range_at_min(self):
        assert _distance_to_range(340, 340, 20) == 0.0

    def test_wrapping_range_outside(self):
        assert _distance_to_range(180, 340, 20) == pytest.approx(160.0)


# ---------------------------------------------------------------------------
# direction_score
# ---------------------------------------------------------------------------


class TestDirectionScore:
    def test_inside_range(self):
        assert direction_score(300, 270, 330) == 1.0

    def test_at_range_edge(self):
        assert direction_score(270, 270, 330) == 1.0

    def test_gaussian_decay_30deg(self):
        # 30° outside with sigma=30 → exp(-1/2) ≈ 0.6065
        result = direction_score(240, 270, 330, sigma=30)
        assert result == pytest.approx(math.exp(-0.5), abs=0.001)

    def test_gaussian_decay_60deg(self):
        # 60° outside → exp(-2) ≈ 0.1353
        result = direction_score(210, 270, 330, sigma=30)
        assert result == pytest.approx(math.exp(-2), abs=0.001)

    def test_wrapping_range_inside(self):
        assert direction_score(10, 340, 20) == 1.0

    def test_wrapping_range_outside(self):
        result = direction_score(180, 340, 20)
        assert result < 0.01  # far outside

    def test_none_value(self):
        assert direction_score(None, 270, 330) is None

    def test_none_range(self):
        assert direction_score(300, None, 330) is None
        assert direction_score(300, 270, None) is None

    def test_default_sigma_decay(self):
        """Default sigma decay: sigma° outside = exp(-0.5) ≈ 0.607."""
        sigma = DEFAULT_DIRECTION_SIGMA
        # Value exactly sigma degrees below range min (270)
        result = direction_score(270 - sigma, 270, 330)
        assert result == pytest.approx(math.exp(-0.5), abs=0.001)

    def test_larger_sigma_higher_score(self):
        s30 = direction_score(240, 270, 330, sigma=30)
        s60 = direction_score(240, 270, 330, sigma=60)
        assert s60 > s30


# ---------------------------------------------------------------------------
# range_score
# ---------------------------------------------------------------------------


class TestRangeScore:
    def test_inside_range(self):
        assert range_score(1.5, 1.0, 2.0) == 1.0

    def test_at_min_edge(self):
        assert range_score(1.0, 1.0, 2.0) == 1.0

    def test_at_max_edge(self):
        assert range_score(2.0, 1.0, 2.0) == 1.0

    def test_half_width_below(self):
        # width=1.0, 0.5 below min → 0.5
        assert range_score(0.5, 1.0, 2.0) == pytest.approx(0.5)

    def test_one_width_below(self):
        assert range_score(0.0, 1.0, 2.0) == pytest.approx(0.0)

    def test_beyond_one_width_clamped(self):
        assert range_score(-1.0, 1.0, 2.0) == 0.0

    def test_above_max_symmetric(self):
        assert range_score(2.5, 1.0, 2.0) == pytest.approx(0.5)

    def test_point_preference(self):
        # range_min == range_max, width falls back to 1.0
        assert range_score(10.0, 10.0, 10.0) == 1.0
        assert range_score(10.5, 10.0, 10.0) == pytest.approx(0.5)

    def test_none_value(self):
        assert range_score(None, 1.0, 2.0) is None

    def test_none_range(self):
        assert range_score(1.5, None, 2.0) is None
        assert range_score(1.5, 1.0, None) is None


# ---------------------------------------------------------------------------
# preference_score
# ---------------------------------------------------------------------------


def _make_prefs(**kwargs):
    """Create a mock UserSurfSpotPreferences with given field values."""
    from surf.services.scoring import TIDE_PHASE_RANGES

    prefs = MagicMock()
    # Set all pref fields to None by default
    for _dim_name, dim_cfg in [
        ("swell_direction", ("best_swell_direction_min", "best_swell_direction_max")),
        ("swell_size", ("best_swell_size_min", "best_swell_size_max")),
        ("swell_period", ("best_swell_wave_period_min", "best_swell_wave_period_max")),
        ("wind_direction", ("best_wind_direction_min", "best_wind_direction_max")),
        ("wind_speed", ("best_wind_speed_min", "best_wind_speed_max")),
    ]:
        setattr(prefs, dim_cfg[0], kwargs.get(dim_cfg[0], None))
        setattr(prefs, dim_cfg[1], kwargs.get(dim_cfg[1], None))
    # Tide phase properties (computed from best_tide)
    best_tide = kwargs.get("best_tide", None)
    prefs.best_tide = best_tide
    r = TIDE_PHASE_RANGES.get(best_tide) if best_tide else None
    prefs.best_tide_phase_min = r[0] if r else None
    prefs.best_tide_phase_max = r[1] if r else None
    # Sea level gate fields
    prefs.best_sea_level_min = kwargs.get("best_sea_level_min", None)
    prefs.best_sea_level_max = kwargs.get("best_sea_level_max", None)
    # Weight fields default to model defaults (0-100 percentages)
    weight_defaults = {
        "weight_swell_direction": 11,
        "weight_swell_size": 23,
        "weight_swell_period": 7,
        "weight_wind_direction": 27,
        "weight_wind_speed": 23,
        "weight_tide": 9,
    }
    for w, default in weight_defaults.items():
        setattr(prefs, w, kwargs.get(w, default))
    return prefs


# Weather row where all values are squarely inside typical pref ranges
GOOD_WEATHER = {
    "swell_direction": 300,
    "swell_height": 1.5,
    "swell_period": 12,
    "wind_direction": 90,
    "wind_speed": 10,
    "tide_phase": 0.1,
    "tide_height": -0.3,
}

# Full prefs matching GOOD_WEATHER
FULL_PREFS = {
    "best_swell_direction_min": 270,
    "best_swell_direction_max": 330,
    "best_swell_size_min": 1.0,
    "best_swell_size_max": 2.0,
    "best_swell_wave_period_min": 8,
    "best_swell_wave_period_max": 14,
    "best_wind_direction_min": 60,
    "best_wind_direction_max": 120,
    "best_wind_speed_min": 0,
    "best_wind_speed_max": 15,
    "best_tide": "low",
}


class TestPreferenceScore:
    def test_all_dimensions_in_range(self):
        prefs = _make_prefs(**FULL_PREFS)
        score = preference_score(GOOD_WEATHER, prefs)
        assert score == pytest.approx(1.0)

    def test_no_prefs_returns_none(self):
        prefs = _make_prefs()  # all None
        assert preference_score(GOOD_WEATHER, prefs) is None

    def test_partial_prefs_only_scores_configured(self):
        # Only swell direction configured
        prefs = _make_prefs(
            best_swell_direction_min=270,
            best_swell_direction_max=330,
        )
        score = preference_score(GOOD_WEATHER, prefs)
        assert score is not None
        # Value 300 is inside 270-330 → 1.0 for that dimension
        assert score == pytest.approx(1.0)

    def test_partial_prefs_bad_value(self):
        # Only swell direction configured, but value far outside
        prefs = _make_prefs(
            best_swell_direction_min=90,
            best_swell_direction_max=120,
        )
        weather = {**GOOD_WEATHER, "swell_direction": 300}
        score = preference_score(weather, prefs)
        assert score is not None
        assert score < 0.01  # ~180° away

    def test_custom_weights_dominate(self):
        # Set swell_direction weight very high, value is perfect for swell_dir
        # but bad for wind_speed. Geometric mean still penalizes the bad dim.
        prefs = _make_prefs(
            **FULL_PREFS,
            weight_swell_direction=0.90,
            weight_swell_size=0.025,
            weight_swell_period=0.025,
            weight_wind_direction=0.025,
            weight_wind_speed=0.025,
        )
        # Good swell direction, terrible wind speed (45 km/h, range 0-15)
        weather = {**GOOD_WEATHER, "wind_speed": 45}
        score = preference_score(weather, prefs)
        # Geometric mean: bad wind_speed still pulls score down, plus wind gate
        assert 0.05 < score < 0.8
        # But higher weight on good dim → better than equal weights
        prefs_equal = _make_prefs(**FULL_PREFS)
        score_equal = preference_score(weather, prefs_equal)
        assert score > score_equal

    def test_custom_weights_normalized(self):
        # Weights don't sum to 1 — scoring should still work (normalizes)
        prefs = _make_prefs(
            **FULL_PREFS,
            weight_swell_direction=5,
            weight_swell_size=5,
            weight_swell_period=5,
            weight_wind_direction=5,
            weight_wind_speed=5,
        )
        score = preference_score(GOOD_WEATHER, prefs)
        # All in range, equal weights → 1.0
        assert score == pytest.approx(1.0)

    def test_missing_weather_value_skips_dimension(self):
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "swell_direction": None}
        score = preference_score(weather, prefs)
        # 4 of 5 dimensions still score, all in range → 1.0
        assert score == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# preference_score_breakdown
# ---------------------------------------------------------------------------


class TestPreferenceScoreBreakdown:
    def test_full_breakdown(self):
        prefs = _make_prefs(**FULL_PREFS)
        result = preference_score_breakdown(GOOD_WEATHER, prefs)
        assert result.total == pytest.approx(1.0)
        assert result.total_pct == 100
        assert result.configured_count == 6
        assert len(result.dimensions) == 6
        assert "Swell Direction" in result.dimensions
        assert "Tide" in result.dimensions

    def test_no_prefs_breakdown(self):
        prefs = _make_prefs()
        result = preference_score_breakdown(GOOD_WEATHER, prefs)
        assert result.total is None
        assert result.total_pct is None
        assert result.configured_count == 0
        assert result.dimensions == {}

    def test_partial_prefs_configured_count(self):
        prefs = _make_prefs(
            best_swell_direction_min=270,
            best_swell_direction_max=330,
            best_wind_speed_min=0,
            best_wind_speed_max=15,
        )
        result = preference_score_breakdown(GOOD_WEATHER, prefs)
        assert result.configured_count == 2
        assert len(result.dimensions) == 2


# ---------------------------------------------------------------------------
# Geometric mean behavior
# ---------------------------------------------------------------------------


class TestGeometricMean:
    def test_one_bad_dimension_tanks_score(self):
        """Geometric mean penalizes a single terrible dimension."""
        prefs = _make_prefs(**FULL_PREFS)
        # Swell direction 180° away from 270-330 range → near-zero dim score
        weather = {**GOOD_WEATHER, "swell_direction": 120}
        score = preference_score(weather, prefs)
        # Arithmetic would give ~0.78, geometric should be much lower
        assert score < 0.5

    def test_all_good_still_perfect(self):
        """Geometric mean of all 1.0s = 1.0."""
        prefs = _make_prefs(**FULL_PREFS)
        score = preference_score(GOOD_WEATHER, prefs)
        assert score == pytest.approx(1.0)


# ---------------------------------------------------------------------------
# Surfability gates
# ---------------------------------------------------------------------------


class TestSurfabilityGates:
    def test_tiny_swell_penalized(self):
        """Swell below min gate gets multiplicative penalty."""
        min_sh = SURFABILITY_GATES["min_swell_height_m"]
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "swell_height": min_sh * 0.4}
        score = preference_score(weather, prefs)
        # Gate multiplier = 0.4, plus dim score drops
        assert score < 0.4

    def test_zero_swell_near_zero(self):
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "swell_height": 0.0}
        score = preference_score(weather, prefs)
        assert score < 0.01

    def test_swell_just_above_gate_no_penalty(self):
        """Swell at gate threshold -> no penalty applied."""
        min_sh = SURFABILITY_GATES["min_swell_height_m"]
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "swell_height": min_sh + 0.01}
        score = preference_score(weather, prefs)
        # No gate penalty, only dim range_score matters
        assert score > 0.0

    def test_short_period_penalized(self):
        """Period below min gate gets penalty (floor at 0.2)."""
        min_sp = SURFABILITY_GATES["min_swell_period_s"]
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "swell_period": min_sp * 0.6}
        score = preference_score(weather, prefs)
        # Gate = max(0.2, 0.6) = 0.6, plus dim score drops
        assert score < 0.6

    def test_extreme_wind_penalized(self):
        """Wind above max gate gets penalty."""
        max_ws = SURFABILITY_GATES["max_wind_speed_kmh"]
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "wind_speed": max_ws + 10}
        score = preference_score(weather, prefs)
        # gate = 1 - 10/20 = 0.5, plus dim score drops
        assert score < 0.3

    def test_hurricane_wind_zero(self):
        max_ws = SURFABILITY_GATES["max_wind_speed_kmh"]
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "wind_speed": max_ws + 25}
        score = preference_score(weather, prefs)
        assert score < 0.01

    def test_no_gate_when_above_threshold(self):
        """Good swell height → no swell gate applied."""
        prefs = _make_prefs(**FULL_PREFS)
        # 1.5m swell, well above 0.5m threshold
        score = preference_score(GOOD_WEATHER, prefs)
        assert score == pytest.approx(1.0)

    def test_gates_compound(self):
        """Multiple gates compound: tiny swell + extreme wind -> very low."""
        min_sh = SURFABILITY_GATES["min_swell_height_m"]
        max_ws = SURFABILITY_GATES["max_wind_speed_kmh"]
        prefs = _make_prefs(**FULL_PREFS)
        weather = {
            **GOOD_WEATHER,
            "swell_height": min_sh * 0.4,
            "wind_speed": max_ws + 10,
        }
        score = preference_score(weather, prefs)
        assert score < 0.1


# ---------------------------------------------------------------------------
# Wind direction x speed interaction
# ---------------------------------------------------------------------------


class TestWindDirectionSpeedInteraction:
    """Wind direction penalty attenuated when wind is light."""

    def test_light_wind_wrong_direction_ok(self):
        """3 km/h from wrong direction -> direction essentially ignored."""
        prefs = _make_prefs(**FULL_PREFS)
        # Wind from 270 (pref is 60-120), but only 3 km/h
        weather = {**GOOD_WEATHER, "wind_direction": 270, "wind_speed": 3}
        score = preference_score(weather, prefs)
        # Light wind: direction attenuated to ~1.0, wind speed in range -> high score
        assert score > 0.7

    def test_strong_wind_wrong_direction_bad(self):
        """25 km/h from wrong direction -> full penalty."""
        prefs = _make_prefs(**FULL_PREFS)
        # Wind from 270, 25 km/h (above 15 km/h ramp)
        weather = {**GOOD_WEATHER, "wind_direction": 270, "wind_speed": 25}
        score = preference_score(weather, prefs)
        # Full direction penalty + wind speed out of range -> low
        assert score < 0.3

    def test_moderate_wind_partial_attenuation(self):
        """10 km/h wrong direction -> partial penalty (midpoint of 5-15 ramp)."""
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "wind_direction": 270, "wind_speed": 10}
        score_light = preference_score(
            {**GOOD_WEATHER, "wind_direction": 270, "wind_speed": 3}, prefs
        )
        score_strong = preference_score(
            {**GOOD_WEATHER, "wind_direction": 270, "wind_speed": 25}, prefs
        )
        score = preference_score(weather, prefs)
        # Between light and strong
        assert score_strong < score < score_light

    def test_good_direction_unaffected(self):
        """Right direction + any speed -> attenuation is a noop (gap=0)."""
        prefs = _make_prefs(**FULL_PREFS)
        # Wind from 90 (inside 60-120), various speeds
        score_light = preference_score({**GOOD_WEATHER, "wind_speed": 3}, prefs)
        score_strong = preference_score({**GOOD_WEATHER, "wind_speed": 12}, prefs)
        # Both should be high (direction=1.0, attenuation of 0 gap = still 1.0)
        assert score_light > 0.9
        assert score_strong > 0.9


# ---------------------------------------------------------------------------
# Tide scoring
# ---------------------------------------------------------------------------


class TestTideScoring:
    def test_tide_in_range_scores_1(self):
        """Tide phase inside best_tide range → 1.0 for that dimension."""
        prefs = _make_prefs(best_tide="low")  # phase 0.0-0.2
        weather = {"tide_phase": 0.1, "swell_height": 1.5}
        score = preference_score(weather, prefs)
        assert score is not None
        assert score == pytest.approx(1.0)

    def test_tide_out_of_range_penalized(self):
        """Tide phase far outside best_tide range → low score."""
        prefs = _make_prefs(best_tide="low")  # phase 0.0-0.2
        weather = {"tide_phase": 0.9, "swell_height": 1.5}
        score = preference_score(weather, prefs)
        assert score is not None
        assert score < 0.1

    def test_tide_any_skips_dimension(self):
        """best_tide='any' → tide dimension not scored."""
        prefs = _make_prefs(best_tide="any")
        weather = {"tide_phase": 0.9, "swell_height": 1.5}
        score = preference_score(weather, prefs)
        # No dimensions configured → None
        assert score is None

    def test_tide_none_skips_dimension(self):
        """best_tide=None → tide dimension not scored."""
        prefs = _make_prefs(best_tide=None)
        weather = {"tide_phase": 0.5, "swell_height": 1.5}
        assert preference_score(weather, prefs) is None

    def test_no_tide_data_skips_dimension(self):
        """tide_phase=None in weather row → dimension skipped."""
        prefs = _make_prefs(**FULL_PREFS)
        weather = {**GOOD_WEATHER, "tide_phase": None}
        score = preference_score(weather, prefs)
        # 5 of 6 dimensions still score, all in range → 1.0
        assert score == pytest.approx(1.0)

    def test_mid_tide_in_range(self):
        """Mid tide preference with mid-range phase → high score."""
        prefs = _make_prefs(best_tide="mid")  # phase 0.3-0.7
        weather = {"tide_phase": 0.5, "swell_height": 1.5}
        score = preference_score(weather, prefs)
        assert score == pytest.approx(1.0)

    def test_sea_level_gate_penalty(self):
        """Sea level gate penalizes when tide height is outside auto-derived range."""
        prefs = _make_prefs(
            **FULL_PREFS,
            best_sea_level_min=-0.5,
            best_sea_level_max=0.5,
        )
        # tide_height well below the gate range
        weather = {**GOOD_WEATHER, "tide_height": -1.5}
        score = preference_score(weather, prefs)
        # Should be penalized vs. tide_height inside range
        weather_ok = {**GOOD_WEATHER, "tide_height": 0.0}
        score_ok = preference_score(weather_ok, prefs)
        assert score < score_ok

    def test_sea_level_gate_inactive_without_best_tide(self):
        """Sea level gate doesn't fire when best_tide is not set."""
        prefs = _make_prefs(
            best_swell_size_min=1.0,
            best_swell_size_max=2.0,
            best_sea_level_min=-0.5,
            best_sea_level_max=0.5,
        )
        weather = {"swell_height": 1.5, "tide_height": -2.0}
        score = preference_score(weather, prefs)
        # best_tide is None → gate doesn't fire, no penalty from tide
        weather_ok = {**weather, "tide_height": 0.0}
        score_ok = preference_score(weather_ok, prefs)
        assert score == pytest.approx(score_ok)


# ---------------------------------------------------------------------------
# has_complete_preferences / get_missing_dimensions
# ---------------------------------------------------------------------------


class TestPreferenceCompleteness:
    def test_complete_all_five(self):
        """All 5 non-tide dimensions set → complete."""
        prefs = _make_prefs(**FULL_PREFS)
        assert has_complete_preferences(prefs) is True

    def test_none_prefs(self):
        """None → not complete."""
        assert has_complete_preferences(None) is False

    def test_empty_prefs(self):
        """All fields None → not complete."""
        prefs = _make_prefs()
        assert has_complete_preferences(prefs) is False

    def test_directions_only(self):
        """Only direction windows set → not complete."""
        prefs = _make_prefs(
            best_swell_direction_min=270,
            best_swell_direction_max=330,
            best_wind_direction_min=60,
            best_wind_direction_max=120,
        )
        assert has_complete_preferences(prefs) is False

    def test_missing_one_scalar(self):
        """4 of 5 dimensions set (missing wind_speed) → not complete."""
        prefs = _make_prefs(
            best_swell_direction_min=270,
            best_swell_direction_max=330,
            best_swell_size_min=1.0,
            best_swell_size_max=2.0,
            best_swell_wave_period_min=8,
            best_swell_wave_period_max=14,
            best_wind_direction_min=60,
            best_wind_direction_max=120,
        )
        assert has_complete_preferences(prefs) is False

    def test_tide_not_required(self):
        """All 5 non-tide dims set, no tide → still complete."""
        prefs = _make_prefs(
            best_swell_direction_min=270,
            best_swell_direction_max=330,
            best_swell_size_min=1.0,
            best_swell_size_max=2.0,
            best_swell_wave_period_min=8,
            best_swell_wave_period_max=14,
            best_wind_direction_min=60,
            best_wind_direction_max=120,
            best_wind_speed_min=0,
            best_wind_speed_max=15,
        )
        assert has_complete_preferences(prefs) is True

    def test_get_missing_none_prefs(self):
        """None prefs → all 5 labels returned."""
        missing = get_missing_dimensions(None)
        assert len(missing) == 5
        assert "Swell Direction" in missing
        assert "Wind Speed" in missing

    def test_get_missing_directions_only(self):
        """Only directions set → 3 scalar labels missing."""
        prefs = _make_prefs(
            best_swell_direction_min=270,
            best_swell_direction_max=330,
            best_wind_direction_min=60,
            best_wind_direction_max=120,
        )
        missing = get_missing_dimensions(prefs)
        assert missing == ["Swell Size", "Swell Period", "Wind Speed"]

    def test_get_missing_complete(self):
        """All 5 set → empty list."""
        prefs = _make_prefs(**FULL_PREFS)
        assert get_missing_dimensions(prefs) == []
