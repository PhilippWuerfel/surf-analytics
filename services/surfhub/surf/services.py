"""Surf spot recommendation and analysis services."""

from django.contrib.auth import get_user_model

from weather.services import (
    weather_service_manager,
)

from .models import SurfSpot

User = get_user_model()


class SpotRecommendationService:
    """Service for recommending surf spots based on conditions and user preferences."""

    def __init__(self):
        """Initialize the recommendation service."""
        self.weather_service = weather_service_manager

    def get_recommended_spots_for_user(self, user: User, limit: int = 10) -> list[dict]:
        """Get personalized surf spot recommendations.

        Uses ML analysis of:
        - User's historical sessions and ratings
        - Current/forecasted surf conditions
        - Country or regional preferences
        - Date-specific requirements and preferences (e.g. seasonality)

        Args:
            user: User to get recommendations for
            limit: Maximum number of spots to return

        TBD:
            country: Optional country filter
            region: Optional region filter
            date_range: Optional (start_date, end_date) tuple
            conditions: Optional condition preferences

        Returns:
            List of recommended spots with prediction confidence

        """
        # TODO implement actual recommendation logic
        # retrieve all spots created by the user (limited by count)
        return SurfSpot.objects.filter(created_by=user)[:limit]


# Initialize service instance
recommendation_service = SpotRecommendationService()
