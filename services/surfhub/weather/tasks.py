"""Background tasks for weather data processing."""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from surf.models import SurfSession

from .services import WeatherServiceManager

logger = logging.getLogger(__name__)


@shared_task
def fetch_weather_for_session(session_id):
    """Fetch historical weather data for a specific surf session.

    Args:
        session_id (int): ID of the SurfSession to fetch weather for

    Returns:
        dict: Status and details of the weather fetch operation

    """
    try:
        session = SurfSession.objects.get(id=session_id)
        logger.info(f"Fetching weather data for session {session_id}")

        # Use WeatherServiceManager to fetch historical data
        weather_service = WeatherServiceManager()

        # Get weather data for the session date and location
        weather_data = weather_service.get_weather_data(
            latitude=session.surfspot.latitude,
            longitude=session.surfspot.longitude,
            date=session.date,
        )

        if weather_data:
            logger.info(f"Successfully fetched weather data for session {session_id}")
            return {
                "status": "success",
                "session_id": session_id,
                "weather_data_count": len(weather_data),
            }
        else:
            logger.warning(f"No weather data found for session {session_id}")
            return {
                "status": "no_data",
                "session_id": session_id,
                "message": "No weather data available for this session",
            }

    except SurfSession.DoesNotExist:
        logger.error(f"Session {session_id} does not exist")
        return {
            "status": "error",
            "session_id": session_id,
            "message": "Session not found",
        }
    except Exception as e:
        logger.error(f"Error fetching weather for session {session_id}: {str(e)}")
        return {"status": "error", "session_id": session_id, "message": str(e)}


@shared_task
def update_spot_forecasts():
    """Update weather forecasts for all active surf spots.

    This task should be run periodically (e.g., every hour) to keep
    forecast data fresh for all surf spots in the system.

    Returns:
        dict: Summary of the forecast update operation

    """
    try:
        from surf.models import SurfSpot

        logger.info("Starting periodic forecast update for all spots")

        # Get all active surf spots
        spots = SurfSpot.objects.all()
        weather_service = WeatherServiceManager()

        updated_count = 0
        error_count = 0

        for spot in spots:
            try:
                # Update 3-day forecast for each spot
                end_date = timezone.now().date() + timedelta(days=3)
                weather_data = weather_service.get_weather_data(
                    latitude=spot.latitude,
                    longitude=spot.longitude,
                    date=timezone.now().date(),
                    end_date=end_date,
                )

                if weather_data:
                    updated_count += 1
                    logger.debug(f"Updated forecast for spot {spot.name}")
                else:
                    error_count += 1
                    logger.warning(f"Failed to update forecast for spot {spot.name}")

            except Exception as e:
                error_count += 1
                logger.error(f"Error updating forecast for spot {spot.name}: {str(e)}")

        logger.info(
            f"Forecast update completed: {updated_count} updated, {error_count} errors"
        )

        return {
            "status": "completed",
            "updated_count": updated_count,
            "error_count": error_count,
            "total_spots": spots.count(),
        }

    except Exception as e:
        logger.error(f"Error in periodic forecast update: {str(e)}")
        return {"status": "error", "message": str(e)}


@shared_task
def cleanup_old_weather_data():
    """Clean up old weather data to prevent database bloat.

    Removes weather data older than 30 days, keeping only recent
    data for performance and storage optimization.

    Returns:
        dict: Summary of the cleanup operation

    """
    try:
        from weather.models import WeatherData

        # Delete weather data older than 30 days
        cutoff_date = timezone.now() - timedelta(days=30)
        deleted_count, _ = WeatherData.objects.filter(datetime__lt=cutoff_date).delete()

        logger.info(f"Cleaned up {deleted_count} old weather records")

        return {
            "status": "success",
            "deleted_count": deleted_count,
            "cutoff_date": cutoff_date.isoformat(),
        }

    except Exception as e:
        logger.error(f"Error in weather data cleanup: {str(e)}")
        return {"status": "error", "message": str(e)}
