"""Background tasks for weather data processing."""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from surf.models import SurfSession

from .services import WeatherServiceManager

logger = logging.getLogger(__name__)

MAX_DAYS_PER_REQUEST = 14  # StormGlass allows up to 14 days per request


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
def fetch_forecast_for_spot(spot_id, hours=168):
    """Fetch forecast data for a surf spot.

    This task fetches and caches 3-day forecast data for a specific surf spot.
    Used when creating new spots or refreshing forecast data on demand.

    Args:
        spot_id (int): ID of the SurfSpot to fetch forecast for
        hours (int): Number of hours of forecast to fetch (default 168 for 7 days)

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

        # Fetch fresh 7-day forecast (168 hours) from API and save to database
        weather_service.fetch_and_save_forecast(spot, hours=hours)

        # Return database count for reporting
        forecast_data = weather_service.get_forecast_from_db(spot, hours=hours)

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
                # Fetch fresh 7-day forecast (168 hours) from API and save to database
                weather_service.fetch_and_save_forecast(spot, hours=168)

                # Check if data was saved successfully
                weather_data = weather_service.get_forecast_from_db(spot, hours=168)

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

        from surf.models import SurfSession
        from weather.models import WeatherData

        logger.info("Starting historical data gap analysis for session days")

        # Step 1: Group sessions by surf spot to optimize API calls
        # Result: {spot_id: {date1, date2, date3}} - set of unique session dates per spot
        sessions_by_spot = defaultdict(set)

        for session in SurfSession.objects.select_related("surfspot").all():
            # Only consider sessions at spots with coordinates (needed for weather API)
            if session.surfspot.latitude and session.surfspot.longitude:
                # Use set to automatically deduplicate multiple sessions on same date
                sessions_by_spot[session.surfspot.id].add(session.datetime.date())

        # Step 2: Analyze each spot for missing historical weather data
        spots_needing_data = {}
        total_sessions_checked = (
            0  # Counter for reporting: total unique session days analyzed
        )

        for spot_id, session_dates in sessions_by_spot.items():
            # Count unique session days across all spots (for final report)
            total_sessions_checked += len(session_dates)
            missing_dates = []  # Will collect dates that need weather data fetching

            # Get the SurfSpot object for this spot_id (any session will do)
            spot = (
                SurfSession.objects.select_related("surfspot")
                .filter(surfspot_id=spot_id)
                .first()
                .surfspot
            )

            # Step 3: Check each session date for existing weather data
            for session_date in session_dates:
                # Check if we already have weather data for this spot on this date
                # (from any source: Open-Meteo, StormGlass, etc.)
                has_weather_data = WeatherData.objects.filter(
                    surfspot=spot, datetime__date=session_date
                ).exists()

                # If we don't have weather data, we need to fetch it
                if not has_weather_data:
                    missing_dates.append(session_date)

            if missing_dates:
                # Step 4: Smart batching to minimize API calls
                # StormGlass allows up to 14 days per request, so batch efficiently

                # Remove duplicates and sort dates chronologically for optimal batching
                missing_dates = sorted(set(missing_dates))

                # Batch dates into ranges of up to 14 days each
                batch_count = 0
                batches = {}
                for i, curr_missing_date in enumerate(missing_dates):
                    # print(i, curr_missing_date)
                    if i == 0:
                        batches[batch_count] = {
                            "start_date": curr_missing_date,
                            "end_date": curr_missing_date,
                        }
                        continue  # Skip first date, nothing to compare yet

                    # calculate time delta between consecutive missing dates and make sure they are < MAX_DAYS_PER_REQUEST
                    delta_days = (curr_missing_date - missing_dates[i - 1]).days
                    if delta_days <= MAX_DAYS_PER_REQUEST:
                        # temp save current batch_end_date
                        batches[batch_count]["end_date"] = curr_missing_date
                        # Continue current batch
                        continue
                    else:
                        # curr_missing_date is too far from previous date, start new batch
                        batch_count += 1
                        batches[batch_count] = {
                            "start_date": curr_missing_date,
                            "end_date": curr_missing_date,
                        }

                # Convert batches dict to list of (start_date, end_date) tuples
                date_ranges = []
                for batch in batches.values():
                    date_ranges.append((batch["start_date"], batch["end_date"]))

                spots_needing_data[spot_id] = {
                    "spot_name": spot.name,
                    "coordinates": (float(spot.latitude), float(spot.longitude)),
                    "session_count": len(session_dates),
                    "missing_count": len(missing_dates),
                    "date_ranges": date_ranges,
                    "missing_dates": missing_dates,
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

        # Check if we already have any weather data for this date range
        has_data_in_range = WeatherData.objects.filter(
            surfspot=spot, datetime__range=(start_datetime, end_datetime)
        ).exists()

        if has_data_in_range:
            logger.info(
                f"Weather data already exists for {spot.name} ({date_range_str})"
            )
            return {
                "status": "skipped",
                "reason": "data_already_exists",
            }

        # Fetch historical data using WeatherServiceManager
        weather_service = WeatherServiceManager()

        # Get historical weather data for the date range (let it fail where it actually fails)
        try:
            raw_data = weather_service.historical_service.get_raw_data(
                float(spot.latitude),
                float(spot.longitude),
                start_date=start_date,
                end_date=end_date,
            )
            from weather.models import WeatherData

            # Save raw StormGlass data to database
            WeatherData.create_from_stormglass(spot, raw_data)

            logger.info(
                f"Successfully fetched and saved {len(raw_data)} hours of historical data for {spot.name} ({date_range_str})"
            )
            return {
                "status": "success",
                "spot_id": spot_id,
                "spot_name": spot.name,
                "date_range": f"{start_date_str} to {end_date_str}",
                "hours_fetched": len(raw_data),
            }
        except Exception as e:
            # Import here to avoid circular imports
            from weather.services import (
                APIRequestFailedError,
                QuotaExceededError,
                RateLimitExceededError,
            )

            if isinstance(e, RateLimitExceededError):
                logger.warning(
                    f"Rate limit exceeded for {spot.name} ({date_range_str}) - not retrying"
                )
                # Don't retry rate limit errors - fail immediately with clear message
                raise RateLimitExceededError(
                    f"StormGlass daily rate limit exceeded for {spot.name} ({date_range_str}). "
                    f"Try again tomorrow."
                ) from e
            elif isinstance(e, QuotaExceededError):
                logger.warning(
                    f"API quota exceeded for {spot.name} ({date_range_str}) - not retrying"
                )
                # Don't retry quota errors - fail immediately with clear message
                raise QuotaExceededError(
                    f"StormGlass API quota exceeded for {spot.name} ({date_range_str}). "
                    f"Upgrade plan or wait for billing cycle reset."
                ) from e
            elif isinstance(e, APIRequestFailedError):
                logger.error(
                    f"API request failed for {spot.name} ({date_range_str}): {str(e)}"
                )
                # Let Celery retry with exponential backoff for network/API issues
                raise self.retry(exc=e) from e
            else:
                # Unknown error, let it bubble up
                raise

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
