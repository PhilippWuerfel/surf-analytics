"""Spot recommendation service."""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.db.models import Q, QuerySet

from weather.services import weather_service_manager

from ..models import SurfSpot

User = get_user_model()


class SpotRecommendationService:
    """Service for recommending surf spots based on conditions and user preferences."""

    def __init__(self) -> None:
        self.weather_service = weather_service_manager

    def get_recommended_spots_for_user(self, user: User, limit: int = 10) -> QuerySet:
        """Get recommended spots for a user. TODO: implement actual scoring."""
        return SurfSpot.objects.filter(Q(created_by=user) | Q(visibility="public"))[
            :limit
        ]


# Initialize service instance
recommendation_service = SpotRecommendationService()
