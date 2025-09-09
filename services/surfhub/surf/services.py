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

    def get_top_spots_for_user(self, user: User, limit: int = 10) -> list[dict]:
        """Get user's spots (no scoring/ranking)."""
        # TODO implement actual recommendation logic
        # retrieve all spots created by the user
        spots = SurfSpot.objects.filter(created_by=user)

        spot_list = []

        for spot in spots:
            spot_list.append({"spot": spot})

        # Return user's spots (limited by count)
        return spot_list[:limit]


# Initialize service instance
recommendation_service = SpotRecommendationService()
