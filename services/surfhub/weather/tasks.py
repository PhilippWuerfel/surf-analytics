"""Background tasks for weather data processing."""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from surf.models import SurfSession

from .services import WeatherServiceManager

logger = logging.getLogger(__name__)


@shared_task
def fetch_historical_forecast_for_session(session_id):
    """Fetch historical weather data for a specific surf session.

    This task retrieves weather conditions for sessions that occurred in the past
    and don't have weather context. It uses historical weather APIs (like StormGlass)
    to provide surf condition information for completed sessions.

    Args:
        session_id (int): ID of the SurfSession to fetch historical weather for

    Returns:
        dict: Status and details of the historical weather fetch operation

    """
    try:
        session = SurfSession.objects.get(id=session_id)
        logger.info(f"Fetching weather data for session {session_id}")

        # Use WeatherServiceManager to fetch historical data
        weather_service = WeatherServiceManager()

        # Get historical weather data for the session date and location
        weather_data = weather_service.get_historical_conditions(
            latitude=session.surfspot.latitude,
            longitude=session.surfspot.longitude,
            start_date=session.date,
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
def fetch_forecast_for_spot(spot_id):
    """Fetch forecast data for a surf spot.

    This task fetches and caches 3-day forecast data for a specific surf spot.
    Used when creating new spots or refreshing forecast data on demand.

    Args:
        spot_id (int): ID of the SurfSpot to fetch forecast for

    Returns:
        dict: Status and details of the forecast fetch operation

    """
    try:
        from surf.models import SurfSpot

        spot = SurfSpot.objects.get(id=spot_id)
        logger.info(f"Fetching forecast for spot: {spot.name}")

        if not (spot.latitude and spot.longitude):
            return {
                "status": "skipped",
                "spot_id": spot_id,
                "message": "Spot has no coordinates",
            }

        # Use WeatherServiceManager to fetch and cache forecast
        weather_service = WeatherServiceManager()

        # Get 3-day forecast (72 hours) and cache it
        forecast_data = weather_service.get_cached_forecast(
            spot,
            hours=72,
            max_age_hours=0,  # Force fresh fetch
        )

        if forecast_data:
            logger.info(
                f"Successfully fetched forecast for spot {spot.name} ({len(forecast_data)} hours)"
            )
            return {
                "status": "success",
                "spot_id": spot_id,
                "spot_name": spot.name,
                "forecast_hours": len(forecast_data),
            }
        else:
            logger.warning(f"No forecast data available for spot {spot.name}")
            return {
                "status": "no_data",
                "spot_id": spot_id,
                "message": "No forecast data available",
            }

    except SurfSpot.DoesNotExist:
        logger.error(f"Spot {spot_id} does not exist")
        return {"status": "error", "spot_id": spot_id, "message": "Spot not found"}
    except Exception as e:
        logger.error(f"Error fetching forecast for spot {spot_id}: {str(e)}")
        return {"status": "error", "spot_id": spot_id, "message": str(e)}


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
                # Update 3-day forecast (72 hours) for each spot using cached method
                # This will fetch fresh data if cache is stale (older than 1 hour)
                weather_data = weather_service.get_cached_forecast(
                    spot, hours=72, max_age_hours=1
                )

                if weather_data:
                    updated_count += 1
                    logger.debug(
                        f"Updated forecast for spot {spot.name} ({len(weather_data)} hours)"
                    )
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


@shared_task(bind=True, max_retries=2, default_retry_delay=300)
def analyze_historical_data_gaps(self):
    """Analyze surf sessions to identify missing 24-hour historical surf condition data.

    Groups sessions by surf spot and identifies complete days that need historical data.
    Creates optimized date range requests to minimize StormGlass API calls while ensuring
    we have complete 24-hour historical data for each session day.

    Returns:
        dict: Analysis results with missing date ranges per spot

    """
    try:
        from collections import defaultdict
        from datetime import datetime

        from surf.models import SurfSession
        from weather.models import WeatherData

        logger.info("Starting historical data gap analysis for session days")

        # Group sessions by surf spot to optimize API calls
        sessions_by_spot = defaultdict(set)

        for session in SurfSession.objects.select_related("surfspot").all():
            # Only consider sessions at spots with coordinates
            if session.surfspot.latitude and session.surfspot.longitude:
                sessions_by_spot[session.surfspot.id].add(session.datetime.date())

        # Analyze each spot for missing historical data
        spots_needing_data = {}
        total_sessions_checked = 0

        for spot_id, session_dates in sessions_by_spot.items():
            total_sessions_checked += len(session_dates)
            missing_dates = []

            spot = (
                SurfSession.objects.select_related("surfspot")
                .filter(surfspot_id=spot_id)
                .first()
                .surfspot
            )

            for session_date in session_dates:
                # Check if we have complete 24-hour data for this date
                # We need hourly data covering the full day, not just around session time
                start_datetime = timezone.make_aware(
                    datetime.combine(session_date, datetime.min.time())
                )
                end_datetime = start_datetime + timedelta(days=1)

                # Count existing hourly records for this date
                existing_hours = WeatherData.objects.filter(
                    surfspot=spot, datetime__range=(start_datetime, end_datetime)
                ).count()

                # If we have less than 20 hours of data, consider it incomplete
                # (allows for some missing hours due to API gaps)
                if existing_hours < 20:
                    missing_dates.append(session_date)

            if missing_dates:
                # Group consecutive dates into ranges to optimize API requests
                date_ranges = []
                current_range_start = missing_dates[0]
                current_range_end = missing_dates[0]

                for i in range(1, len(missing_dates)):
                    current_date = missing_dates[i]
                    prev_date = missing_dates[i - 1]

                    # If dates are consecutive, extend current range
                    if (current_date - prev_date).days == 1:
                        current_range_end = current_date
                    else:
                        # Save current range and start new one
                        date_ranges.append((current_range_start, current_range_end))
                        current_range_start = current_date
                        current_range_end = current_date

                # Don't forget the last range
                date_ranges.append((current_range_start, current_range_end))

                spots_needing_data[spot_id] = {
                    "spot_name": spot.name,
                    "coordinates": (float(spot.latitude), float(spot.longitude)),
                    "missing_dates": missing_dates,
                    "date_ranges": date_ranges,
                    "session_count": len(session_dates),
                    "missing_count": len(missing_dates),
                }

        # Create historical data fetch tasks for each date range
        tasks_created = 0
        for spot_id, spot_info in spots_needing_data.items():
            for start_date, end_date in spot_info["date_ranges"]:
                # Queue historical data fetch with staggered delays
                fetch_historical_conditions_date_range.apply_async(
                    args=[spot_id, start_date.isoformat(), end_date.isoformat()],
                    countdown=tasks_created * 15,  # 15 second delay between requests
                )
                tasks_created += 1

        logger.info(
            f"Analysis complete: {len(spots_needing_data)} spots need historical data, "
            f"created {tasks_created} optimized fetch tasks"
        )

        return {
            "status": "success",
            "total_sessions_analyzed": total_sessions_checked,
            "spots_needing_data": len(spots_needing_data),
            "historical_fetch_tasks_created": tasks_created,
            "spots_details": spots_needing_data,
        }

    except Exception as e:
        logger.error(f"Error analyzing historical data gaps: {str(e)}")
        raise self.retry(exc=e) from e


@shared_task(bind=True, max_retries=3, default_retry_delay=900)  # 15 min retry delay
def fetch_historical_conditions_date_range(self, spot_id, start_date_str, end_date_str):
    """Fetch 24-hour historical surf conditions for a date range at a specific spot.

    Uses StormGlass Historical API to retrieve complete daily surf conditions.
    Optimized to request date ranges rather than individual days to minimize API calls.

    Args:
        self: Celery task instance (bound task)
        spot_id (int): SurfSpot ID to fetch data for
        start_date_str (str): Start date string in ISO format (YYYY-MM-DD)
        end_date_str (str): End date string in ISO format (YYYY-MM-DD)

    Returns:
        dict: Fetch result with data count and status

    """
    try:
        from datetime import datetime

        from surf.models import SurfSpot
        from weather.models import WeatherData

        # Parse dates and get spot
        start_date = datetime.fromisoformat(start_date_str).date()
        end_date = datetime.fromisoformat(end_date_str).date()
        spot = SurfSpot.objects.get(id=spot_id)

        date_range_str = (
            f"{start_date} to {end_date}" if start_date != end_date else str(start_date)
        )
        logger.info(
            f"Fetching historical conditions for {spot.name} ({date_range_str})"
        )

        # Check if we already have sufficient data for this range
        start_datetime = timezone.make_aware(
            datetime.combine(start_date, datetime.min.time())
        )
        end_datetime = timezone.make_aware(
            datetime.combine(end_date, datetime.max.time())
        )

        existing_count = WeatherData.objects.filter(
            surfspot=spot, datetime__range=(start_datetime, end_datetime)
        ).count()

        expected_hours = (end_date - start_date).days * 24 + 24

        if existing_count >= expected_hours * 0.8:  # 80% coverage threshold
            logger.info(
                f"Sufficient historical data already exists for {spot.name} ({date_range_str})"
            )
            return {
                "status": "skipped",
                "reason": "sufficient_data_exists",
                "existing_hours": existing_count,
                "expected_hours": expected_hours,
            }

        # TODO: Implement StormGlass Historical API call here
        # Request format should be:
        # - Endpoint: GET /weather/point/historical
        # - Parameters: lat, lng, start, end, params
        # - Date range: start_date to end_date (check API max range limit)
        # - Parameters: wave_height, wave_direction, wave_period, swell_wave_height,
        #               swell_wave_direction, swell_wave_period, wind_speed, wind_direction, etc.

        logger.warning(
            f"StormGlass Historical API not yet implemented for {spot.name} ({date_range_str})"
        )

        return {
            "status": "todo",
            "spot_id": spot_id,
            "spot_name": spot.name,
            "date_range": f"{start_date_str} to {end_date_str}",
            "expected_hours": expected_hours,
            "message": "StormGlass Historical API integration pending - will fetch complete 24h data per day",
        }

    except SurfSpot.DoesNotExist:
        logger.error(f"SurfSpot {spot_id} not found for historical data fetch")
        return {"status": "error", "reason": "spot_not_found"}

    except Exception as e:
        logger.error(
            f"Error fetching historical conditions for spot {spot_id} ({start_date_str} to {end_date_str}): {str(e)}"
        )
        raise self.retry(exc=e) from e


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
