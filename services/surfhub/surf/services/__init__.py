"""Surf app service layer — business logic and data assembly.

Services decouple from Django HTTP (no request/form/response imports),
but use Django ORM freely. Organized by capability.
"""

from ..utils import localize_to_utc
from .analytics import (
    derive_spot_preferences,
    get_session_condition_chart_data,
)
from .forecast import (
    ensure_forecast_fresh,
    get_forecast_day_context,
    get_spot_detail_forecast_context,
    serialize_forecast_day,
)
from .queries import annotate_favorites, can_edit_spot, can_view_spot, visible_spots
from .recommendations import SpotRecommendationService, recommendation_service
from .weather_context import get_hourly_weather

__all__ = [
    # analytics
    "derive_spot_preferences",
    "get_session_condition_chart_data",
    # forecast
    "ensure_forecast_fresh",
    "get_forecast_day_context",
    "get_spot_detail_forecast_context",
    "serialize_forecast_day",
    # queries
    "annotate_favorites",
    "can_edit_spot",
    "can_view_spot",
    "visible_spots",
    # recommendations
    "SpotRecommendationService",
    "recommendation_service",
    # utils
    "localize_to_utc",
    # weather_context
    "get_hourly_weather",
]
