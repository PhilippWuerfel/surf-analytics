"""Spot condition scoring — pure functions for rating forecast hours.

Returns float (0-1) or None. Uses geometric weighted mean so one bad
dimension properly tanks the score. Physical surfability gates (min swell,
min period, max wind) applied as multiplicative penalties.

Layers:
    Preference scoring — forecast vs UserSurfSpotPreferences ranges
    Session-condition scoring — centroid distance (future)
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import TYPE_CHECKING, TypedDict

from surf.schemas import ScoreBreakdown

if TYPE_CHECKING:
    from surf.models import UserSurfSpotPreferences


class DimensionConfig(TypedDict):
    """Maps a scoring dimension to its weather key, pref fields, and scorer."""

    key: str
    pref_min: str
    pref_max: str
    scorer: Callable[[float | None, float | None, float | None], float | None]
    label: str


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Default Gaussian sigma for direction scoring (degrees)
DEFAULT_DIRECTION_SIGMA = 20

# NB21-validated default dimension weights for preference scoring
DEFAULT_WEIGHTS = {
    "swell_direction": 0.11,
    "wind_direction": 0.27,
    "swell_size": 0.23,
    "wind_speed": 0.23,
    "swell_period": 0.07,
    "tide": 0.09,
}

# Maps best_tide categorical preference to tide phase (0.0=low, 1.0=high) ranges.
# Ranges overlap intentionally — mirrors how surfers describe conditions.
TIDE_PHASE_RANGES = {
    "low": (0.0, 0.2),
    "low-mid": (0.1, 0.4),
    "mid": (0.3, 0.7),
    "mid-high": (0.6, 0.9),
    "high": (0.8, 1.0),
}

# Physical surfability gates (NB21-validated defaults).
# Applied as multiplicative penalties after geometric preference mean.
SURFABILITY_GATES = {
    "min_swell_height_m": 0.3,  # below = flat
    "min_swell_period_s": 5.0,  # below = wind chop
    "max_wind_speed_kmh": 40.0,  # above = blown out
}

# Dimension config: maps dimension name to weather_row key, pref field names, and scorer.
# "key" is the weather_row dict key for the forecast value.
# "pref_min"/"pref_max" are the UserSurfSpotPreferences field names.
# "scorer" is the scoring function (direction_score or range_score).
# Adding a new dimension (e.g. tide) = one dict entry.
_DIMENSIONS: dict[str, DimensionConfig] = {}  # populated after function definitions


# ---------------------------------------------------------------------------
# Primitives (shared across layers)
# ---------------------------------------------------------------------------


def _angular_distance(a: float, b: float) -> float:
    """Shortest angular distance between two compass bearings (0-180)."""
    diff = abs(a - b) % 360
    return min(diff, 360 - diff)


def _distance_to_range(value: float, range_min: float, range_max: float) -> float:
    """Shortest angular distance from value to the nearest edge of a circular range."""
    if range_min <= range_max:
        if range_min <= value <= range_max:
            return 0.0
    else:
        # Wrapping range (e.g. 340-20 wraps through north)
        if value >= range_min or value <= range_max:
            return 0.0
    return min(
        _angular_distance(value, range_min),
        _angular_distance(value, range_max),
    )


def direction_score(
    value: float | None,
    range_min: float | None,
    range_max: float | None,
    sigma: float = DEFAULT_DIRECTION_SIGMA,
) -> float | None:
    """Score a compass direction against a preferred range with Gaussian decay.

    Inside range → 1.0. Outside → exp(-dist² / 2σ²).
    Handles 360° wraparound (e.g. range 340-20 spans north).
    sigma=20: 20° outside ≈ 0.61, 40° ≈ 0.14, 60° ≈ 0.01.
    """
    if value is None or range_min is None or range_max is None:
        return None
    dist = _distance_to_range(value, range_min, range_max)
    if dist == 0.0:
        return 1.0
    return math.exp(-(dist**2) / (2 * sigma**2))


def range_score(
    value: float | None,
    range_min: float | None,
    range_max: float | None,
) -> float | None:
    """Score a scalar value against a preferred range with linear decay.

    Inside range → 1.0. Outside → max(0, 1 - dist/width).
    One range-width outside = 0.0.
    """
    if value is None or range_min is None or range_max is None:
        return None
    if range_min <= value <= range_max:
        return 1.0
    width = range_max - range_min
    if width <= 0:
        width = 1.0  # point preference fallback scale
    if value < range_min:
        dist = range_min - value
    else:
        dist = value - range_max
    return max(0.0, 1.0 - dist / width)


# ---------------------------------------------------------------------------
# Layer 2: Preference Scoring
# ---------------------------------------------------------------------------


# Populate dimension config now that scorer functions are defined
_DIMENSIONS = {
    "swell_direction": {
        "key": "swell_direction",
        "pref_min": "best_swell_direction_min",
        "pref_max": "best_swell_direction_max",
        "scorer": direction_score,
        "label": "Swell Direction",
    },
    "swell_size": {
        "key": "swell_height",
        "pref_min": "best_swell_size_min",
        "pref_max": "best_swell_size_max",
        "scorer": range_score,
        "label": "Swell Size",
    },
    "swell_period": {
        "key": "swell_period",
        "pref_min": "best_swell_wave_period_min",
        "pref_max": "best_swell_wave_period_max",
        "scorer": range_score,
        "label": "Swell Period",
    },
    "wind_direction": {
        "key": "wind_direction",
        "pref_min": "best_wind_direction_min",
        "pref_max": "best_wind_direction_max",
        "scorer": direction_score,
        "label": "Wind Direction",
    },
    "wind_speed": {
        "key": "wind_speed",
        "pref_min": "best_wind_speed_min",
        "pref_max": "best_wind_speed_max",
        "scorer": range_score,
        "label": "Wind Speed",
    },
    "tide": {
        "key": "tide_phase",
        "pref_min": "best_tide_phase_min",
        "pref_max": "best_tide_phase_max",
        "scorer": range_score,
        "label": "Tide",
    },
}

# Dimensions required for personalized scoring (matches auto-derive output).
# Tide is excluded: optional, set manually, not auto-derived (ADR-028).
REQUIRED_SCORING_DIMENSIONS = (
    "swell_direction",
    "swell_size",
    "swell_period",
    "wind_direction",
    "wind_speed",
)


def has_complete_preferences(prefs: UserSurfSpotPreferences | None) -> bool:
    """Check if all required scoring dimensions are configured.

    Accepts None (no prefs row) → False.  This is the single gate for
    ranked vs discover in the trip planner.
    """
    if prefs is None:
        return False
    for dim_name in REQUIRED_SCORING_DIMENSIONS:
        dim_cfg = _DIMENSIONS[dim_name]
        if getattr(prefs, dim_cfg["pref_min"], None) is None:
            return False
        if getattr(prefs, dim_cfg["pref_max"], None) is None:
            return False
    return True


def get_missing_dimensions(prefs: UserSurfSpotPreferences | None) -> list[str]:
    """Return labels of required dimensions not yet configured."""
    if prefs is None:
        return [_DIMENSIONS[d]["label"] for d in REQUIRED_SCORING_DIMENSIONS]
    missing = []
    for dim_name in REQUIRED_SCORING_DIMENSIONS:
        dim_cfg = _DIMENSIONS[dim_name]
        if (
            getattr(prefs, dim_cfg["pref_min"], None) is None
            or getattr(prefs, dim_cfg["pref_max"], None) is None
        ):
            missing.append(dim_cfg["label"])
    return missing


def _get_weights(prefs: UserSurfSpotPreferences) -> dict[str, float]:
    """Read and normalize dimension weights from prefs."""
    fields = list(DEFAULT_WEIGHTS.keys())
    raw = {f: getattr(prefs, f"weight_{f}") for f in fields}
    total = sum(raw.values())
    if total <= 0:
        return dict(DEFAULT_WEIGHTS)  # defensive
    return {k: v / total for k, v in raw.items()}


def _apply_surfability_gates(
    score: float, weather_row: dict, prefs: UserSurfSpotPreferences | None = None
) -> float:
    """Apply multiplicative penalties for physically unsurfable conditions."""
    sh = weather_row.get("swell_height")
    sp = weather_row.get("swell_period")
    ws = weather_row.get("wind_speed")

    min_sh = SURFABILITY_GATES["min_swell_height_m"]
    min_sp = SURFABILITY_GATES["min_swell_period_s"]
    max_ws = SURFABILITY_GATES["max_wind_speed_kmh"]

    if sh is not None and sh < min_sh:
        score *= sh / min_sh if min_sh > 0 else 0.0
    if sp is not None and sp < min_sp:
        score *= max(0.2, sp / min_sp)
    if ws is not None and ws > max_ws:
        score *= max(0.0, 1.0 - (ws - max_ws) / 20.0)

    # Sea level gate: penalize when tide height is outside auto-derived range.
    # Only active when best_tide is set (not "any"/None) and sea level bounds exist.
    if prefs is not None:
        tide_pref = getattr(prefs, "best_tide", None)
        if tide_pref and tide_pref != "any":
            sl_min = getattr(prefs, "best_sea_level_min", None)
            sl_max = getattr(prefs, "best_sea_level_max", None)
            tide_h = weather_row.get("tide_height")
            if sl_min is not None and sl_max is not None and tide_h is not None:
                sl_min = float(sl_min)
                sl_max = float(sl_max)
                sl_range = sl_max - sl_min
                if sl_range > 0 and tide_h < sl_min:
                    score *= max(0.0, 1.0 - (sl_min - tide_h) / sl_range)
                elif sl_range > 0 and tide_h > sl_max:
                    score *= max(0.0, 1.0 - (tide_h - sl_max) / sl_range)

    return score


def _attenuate_wind_direction(scores: dict[str, float], weather_row: dict) -> None:
    """Reduce wind direction penalty when wind is light.

    Light wind (< 5 km/h): direction irrelevant, score -> 1.0.
    Strong wind (>= 15 km/h): full direction score applies.
    Linear ramp between 5-15 km/h.
    """
    wind_dir_s = scores.get("wind_direction")
    wind_speed_v = weather_row.get("wind_speed")
    if wind_dir_s is not None and wind_speed_v is not None:
        speed_factor = min(1.0, max(0.0, (wind_speed_v - 5.0) / 10.0))
        scores["wind_direction"] = 1.0 - speed_factor * (1.0 - wind_dir_s)


def _geometric_mean(scores: dict[str, float], weights: dict[str, float]) -> float:
    """Weighted geometric mean — one bad dimension properly tanks the score."""
    total_weight = sum(weights[k] for k in scores)
    if total_weight <= 0:
        return 0.0
    norm_w = {k: weights[k] / total_weight for k in scores}
    # Floor at 0.001 to avoid log(0)
    log_sum = sum(norm_w[k] * math.log(max(s, 0.001)) for k, s in scores.items())
    return math.exp(log_sum)


def preference_score(
    weather_row: dict,
    prefs: UserSurfSpotPreferences,
) -> float | None:
    """Score a forecast hour against user preferences.

    Uses geometric weighted mean so one poor dimension properly tanks the
    score. Physical surfability gates (min swell, min period, max wind)
    applied as multiplicative penalties.

    Returns 0.0-1.0, or None if no preference dimensions are configured.
    Skips dimensions where prefs range is null, renormalizes weights.
    """
    weights = _get_weights(prefs)
    scores = {}

    for dim_name, dim_cfg in _DIMENSIONS.items():
        value = weather_row.get(dim_cfg["key"])
        r_min = getattr(prefs, dim_cfg["pref_min"], None)
        r_max = getattr(prefs, dim_cfg["pref_max"], None)
        s = dim_cfg["scorer"](value, r_min, r_max)
        if s is not None:
            scores[dim_name] = s

    if not scores:
        return None

    _attenuate_wind_direction(scores, weather_row)
    score = _geometric_mean(scores, weights)
    score = _apply_surfability_gates(score, weather_row, prefs)
    return round(score, 3)


def preference_score_breakdown(
    weather_row: dict[str, float | None],
    prefs: UserSurfSpotPreferences,
) -> ScoreBreakdown:
    """Score with per-dimension breakdown for display."""
    weights = _get_weights(prefs)
    scores: dict[str, float] = {}
    configured = 0

    for dim_name, dim_cfg in _DIMENSIONS.items():
        r_min = getattr(prefs, dim_cfg["pref_min"], None)
        r_max = getattr(prefs, dim_cfg["pref_max"], None)
        if r_min is not None and r_max is not None:
            configured += 1

        value = weather_row.get(dim_cfg["key"])
        s = dim_cfg["scorer"](value, r_min, r_max)
        if s is not None:
            scores[dim_name] = s

    if not scores:
        return ScoreBreakdown(
            total=None, total_pct=None, dimensions={}, configured_count=configured
        )

    _attenuate_wind_direction(scores, weather_row)
    total = _geometric_mean(scores, weights)
    if total <= 0:
        return ScoreBreakdown(
            total=None, total_pct=None, dimensions={}, configured_count=configured
        )

    total = _apply_surfability_gates(total, weather_row, prefs)
    dimensions = {_DIMENSIONS[k]["label"]: round(v, 3) for k, v in scores.items()}

    return ScoreBreakdown(
        total=round(total, 3),
        total_pct=round(total * 100),
        dimensions=dimensions,
        configured_count=configured,
    )


# ---------------------------------------------------------------------------
# Layer 3: Baseline Surfability (no user preferences)
# ---------------------------------------------------------------------------


def baseline_surfability(weather_row: dict) -> float | None:
    """Score physical surfability without user preferences.

    Uses SURFABILITY_GATES (min swell, min period, max wind) to produce
    a rough 0-1 score. No direction or tide scoring — purely "is it surfable?"
    Returns None when no relevant forecast data is available.
    """
    sh = weather_row.get("swell_height")
    sp = weather_row.get("swell_period")
    ws = weather_row.get("wind_speed")
    if sh is None and sp is None and ws is None:
        return None

    score = 1.0
    if sh is not None:
        score *= min(1.0, sh / SURFABILITY_GATES["min_swell_height_m"])
    if sp is not None:
        score *= min(1.0, sp / SURFABILITY_GATES["min_swell_period_s"])
    if ws is not None and ws > SURFABILITY_GATES["max_wind_speed_kmh"]:
        score *= max(0.0, 1.0 - (ws - SURFABILITY_GATES["max_wind_speed_kmh"]) / 20.0)
    return round(score, 3)
