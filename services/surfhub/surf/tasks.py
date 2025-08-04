"""Background tasks for surf session and spot analysis."""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

logger = logging.getLogger(__name__)


@shared_task
def analyze_session_performance(session_id):
    """Analyze surf session performance against weather conditions.

    This task correlates session ratings with weather conditions
    to build data for the recommendation engine.

    Args:
        session_id (int): ID of the SurfSession to analyze

    Returns:
        dict: Analysis results and performance metrics

    """
    try:
        from weather.models import WeatherData

        from .models import SurfSession

        session = SurfSession.objects.get(id=session_id)
        logger.info(f"Analyzing performance for session {session_id}")

        # Get weather data for the session time and location
        weather_data = WeatherData.objects.filter(
            latitude=session.surfspot.latitude,
            longitude=session.surfspot.longitude,
            datetime__date=session.date,
        ).first()

        if not weather_data:
            logger.warning(f"No weather data found for session {session_id}")
            return {
                "status": "no_weather_data",
                "session_id": session_id,
                "message": "No weather data available for analysis",
            }

        # Calculate performance metrics
        analysis = {
            "session_id": session_id,
            "session_rating": session.overall_rating
            if hasattr(session, "overall_rating")
            else None,
            "wave_height": weather_data.wave_height,
            "wind_speed": weather_data.wind_speed_10m,
            "swell_height": weather_data.swell_wave_height,
            "conditions_score": _calculate_conditions_score(weather_data),
            "performance_correlation": None,  # To be calculated with ML later
        }

        # Store analysis results (could be saved to a new model later)
        logger.info(f"Analysis completed for session {session_id}")

        return {"status": "success", "analysis": analysis}

    except Exception as e:
        logger.error(f"Error analyzing session {session_id}: {str(e)}")
        return {"status": "error", "session_id": session_id, "message": str(e)}


@shared_task
def update_spot_recommendations():
    """Update recommendation scores for all surf spots based on current conditions.

    This task runs the recommendation algorithm to score all spots
    based on current weather conditions and user preferences.

    Returns:
        dict: Summary of the recommendation update

    """
    try:
        from weather.models import WeatherData

        from .models import SurfSpot

        logger.info("Updating spot recommendations")

        spots = SurfSpot.objects.all()
        updated_count = 0

        for spot in spots:
            try:
                # Get current weather data for the spot
                current_weather = WeatherData.objects.filter(
                    latitude=spot.latitude,
                    longitude=spot.longitude,
                    datetime__gte=timezone.now() - timedelta(hours=1),
                ).first()

                if current_weather:
                    # Calculate recommendation score
                    score = _calculate_recommendation_score(spot, current_weather)

                    # Could store this in a SpotRecommendation model
                    logger.debug(f"Updated recommendation for {spot.name}: {score}")
                    updated_count += 1

            except Exception as e:
                logger.error(f"Error updating recommendation for {spot.name}: {str(e)}")

        logger.info(f"Updated recommendations for {updated_count} spots")

        return {
            "status": "success",
            "updated_count": updated_count,
            "total_spots": spots.count(),
        }

    except Exception as e:
        logger.error(f"Error updating recommendations: {str(e)}")
        return {"status": "error", "message": str(e)}


def _calculate_conditions_score(weather_data):
    """Calculate a simple conditions score from weather data.

    Args:
        weather_data: WeatherData instance

    Returns:
        float: Score from 0-10 representing surf conditions quality

    """
    try:
        # Simple scoring algorithm (can be enhanced with ML later)
        wave_score = (
            min(weather_data.wave_height or 0, 3) / 3 * 4
        )  # Max 4 points for wave height
        swell_score = (
            min(weather_data.swell_wave_height or 0, 2) / 2 * 3
        )  # Max 3 points for swell
        wind_penalty = (
            max(0, (weather_data.wind_speed_10m or 0) - 15) / 10
        )  # Penalty for strong wind

        score = max(0, wave_score + swell_score - wind_penalty)
        return round(score, 1)

    except Exception:
        return 0.0


def _calculate_recommendation_score(spot, weather_data):
    """Calculate recommendation score for a spot based on current conditions.

    Args:
        spot: SurfSpot instance
        weather_data: WeatherData instance

    Returns:
        float: Recommendation score from 0-10

    """
    try:
        base_score = _calculate_conditions_score(weather_data)

        # Add spot-specific adjustments
        # This could incorporate user preferences, historical performance, etc.

        return min(10.0, base_score)

    except Exception:
        return 0.0
