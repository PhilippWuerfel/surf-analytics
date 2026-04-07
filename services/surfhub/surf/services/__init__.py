"""Surf app service layer — business logic and data assembly.

Services decouple from Django HTTP (no request/form/response imports),
but use Django ORM freely. Organized by capability.
"""

from ..utils import localize_to_utc
from .analytics import (
    MIN_OBSERVATIONS_FOR_SUGGEST,
    derive_spot_preferences,
    get_insights_tab_context,
    get_session_condition_chart_data,
    get_suggest_threshold_context,
)
from .forecast import (
    ensure_forecast_fresh,
    get_forecast_day_context,
    get_spot_detail_forecast_context,
    serialize_forecast_day,
)
from .garmin import process_garmin_csv_upload_for_spot
from .merge import find_overlapping_session
from .queries import (
    annotate_favorites,
    can_edit_spot,
    can_view_spot,
    get_filtered_sessions,
    get_filtered_spots,
    visible_spots,
)
from .recommendations import SpotRecommendationService, recommendation_service
from .scoring import (
    DEFAULT_DIRECTION_SIGMA,
    DEFAULT_WEIGHTS,
    SURFABILITY_GATES,
    TIDE_PHASE_RANGES,
    get_missing_dimensions,
    preference_score,
    preference_score_breakdown,
)
from .weather import (
    get_hourly_weather,
    get_session_detail_context,
    get_spot_check_detail_context,
)

__all__ = [
    # analytics
    "MIN_OBSERVATIONS_FOR_SUGGEST",
    "derive_spot_preferences",
    "get_insights_tab_context",
    "get_session_condition_chart_data",
    "get_suggest_threshold_context",
    # garmin
    "process_garmin_csv_upload_for_spot",
    # merge
    "find_overlapping_session",
    # forecast
    "ensure_forecast_fresh",
    "get_forecast_day_context",
    "get_spot_detail_forecast_context",
    "serialize_forecast_day",
    # queries
    "annotate_favorites",
    "can_edit_spot",
    "can_view_spot",
    "get_filtered_sessions",
    "get_filtered_spots",
    "visible_spots",
    # recommendations
    "SpotRecommendationService",
    "recommendation_service",
    # scoring
    "DEFAULT_DIRECTION_SIGMA",
    "DEFAULT_WEIGHTS",
    "SURFABILITY_GATES",
    "TIDE_PHASE_RANGES",
    "get_missing_dimensions",
    "preference_score",
    "preference_score_breakdown",
    # utils
    "localize_to_utc",
    # weather
    "get_spot_check_detail_context",
    "get_hourly_weather",
    "get_session_detail_context",
]
