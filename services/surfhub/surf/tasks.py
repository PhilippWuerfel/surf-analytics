"""Background tasks for surf session analytics."""

import logging
from datetime import timedelta

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def update_spot_session_metrics():
    """Update session-based metrics for all surf spots.

    For each surf spot, calculates average min/max values for:
    - Swell direction (degrees)
    - Swell size (meters)
    - Wind direction (degrees)
    - Wind speed (km/h)

    These metrics are calculated from all sessions at each spot that have
    associated weather data (forecast or historical).

    The calculation groups weather data by session, calculates min/max for each
    session, then averages those min/max values across all sessions.

    Returns:
        dict: Summary of the update operation including spots processed

    """
    try:
        from surf.models import SurfSpot
        from weather.models import WeatherData

        logger.info("Starting session metrics update for all spots")

        spots = SurfSpot.objects.all()
        updated_count = 0
        skipped_count = 0
        error_count = 0

        for spot in spots:
            try:
                # Get all sessions for this spot
                sessions = spot.sessions.all()

                if not sessions.exists():
                    skipped_count += 1
                    logger.debug(f"Skipping {spot.name} - no sessions")
                    continue

                # Collect min/max values for each session
                session_swell_direction_mins = []
                session_swell_direction_maxs = []
                session_swell_size_mins = []
                session_swell_size_maxs = []
                session_swell_wave_period_mins = []
                session_swell_wave_period_maxs = []
                session_wind_direction_mins = []
                session_wind_direction_maxs = []
                session_wind_speed_mins = []
                session_wind_speed_maxs = []

                for session in sessions:
                    # Get all weather data that overlaps with the session duration
                    # Weather data is stored hourly, so we get all hourly records
                    # that fall within the session time window
                    session_start = session.datetime
                    session_end = (
                        session.datetime + session.elapsed_time
                        if session.elapsed_time
                        else session.datetime + timedelta(hours=1)
                    )

                    # Expand window by 1 hour on each side to catch boundary conditions
                    time_window_start = session_start - timedelta(hours=1)
                    time_window_end = session_end + timedelta(hours=1)

                    weather_data_list = WeatherData.objects.filter(
                        surfspot=spot,
                        datetime__gte=time_window_start,
                        datetime__lte=time_window_end,
                    ).order_by("datetime")

                    if not weather_data_list.exists():
                        continue

                    # Extract all values from weather data during the session
                    swell_directions = [
                        w.swell_wave_direction
                        for w in weather_data_list
                        if w.swell_wave_direction is not None
                    ]
                    swell_sizes = [
                        w.swell_wave_height
                        for w in weather_data_list
                        if w.swell_wave_height is not None
                    ]
                    swell_wave_periods = [
                        w.swell_wave_period
                        for w in weather_data_list
                        if w.swell_wave_period is not None
                    ]
                    wind_directions = [
                        w.wind_direction
                        for w in weather_data_list
                        if w.wind_direction is not None
                    ]
                    wind_speeds = [
                        w.wind_speed
                        for w in weather_data_list
                        if w.wind_speed is not None
                    ]

                    # Calculate min/max for this session from all weather data points
                    if swell_directions:
                        session_swell_direction_mins.append(min(swell_directions))
                        session_swell_direction_maxs.append(max(swell_directions))

                    if swell_sizes:
                        session_swell_size_mins.append(min(swell_sizes))
                        session_swell_size_maxs.append(max(swell_sizes))

                    if swell_wave_periods:
                        session_swell_wave_period_mins.append(min(swell_wave_periods))
                        session_swell_wave_period_maxs.append(max(swell_wave_periods))

                    if wind_directions:
                        session_wind_direction_mins.append(min(wind_directions))
                        session_wind_direction_maxs.append(max(wind_directions))

                    if wind_speeds:
                        session_wind_speed_mins.append(min(wind_speeds))
                        session_wind_speed_maxs.append(max(wind_speeds))

                # Check if we have any session data
                if not any(
                    [
                        session_swell_direction_mins,
                        session_swell_size_mins,
                        session_wind_direction_mins,
                        session_wind_speed_mins,
                    ]
                ):
                    skipped_count += 1
                    logger.debug(f"Skipping {spot.name} - no weather data for sessions")
                    continue

                # Calculate average of min/max values across all sessions
                if session_swell_direction_mins:
                    spot.session_swell_direction_min_avg = sum(
                        session_swell_direction_mins
                    ) / len(session_swell_direction_mins)
                if session_swell_direction_maxs:
                    spot.session_swell_direction_max_avg = sum(
                        session_swell_direction_maxs
                    ) / len(session_swell_direction_maxs)

                if session_swell_size_mins:
                    spot.session_swell_size_min_avg = sum(
                        session_swell_size_mins
                    ) / len(session_swell_size_mins)
                if session_swell_size_maxs:
                    spot.session_swell_size_max_avg = sum(
                        session_swell_size_maxs
                    ) / len(session_swell_size_maxs)

                if session_swell_wave_period_mins:
                    spot.session_swell_wave_period_min_avg = sum(
                        session_swell_wave_period_mins
                    ) / len(session_swell_wave_period_mins)
                if session_swell_wave_period_maxs:
                    spot.session_swell_wave_period_max_avg = sum(
                        session_swell_wave_period_maxs
                    ) / len(session_swell_wave_period_maxs)

                if session_wind_direction_mins:
                    spot.session_wind_direction_min_avg = sum(
                        session_wind_direction_mins
                    ) / len(session_wind_direction_mins)
                if session_wind_direction_maxs:
                    spot.session_wind_direction_max_avg = sum(
                        session_wind_direction_maxs
                    ) / len(session_wind_direction_maxs)

                if session_wind_speed_mins:
                    spot.session_wind_speed_min_avg = sum(
                        session_wind_speed_mins
                    ) / len(session_wind_speed_mins)
                if session_wind_speed_maxs:
                    spot.session_wind_speed_max_avg = sum(
                        session_wind_speed_maxs
                    ) / len(session_wind_speed_maxs)

                # Save the updated spot
                spot.save()
                updated_count += 1

                logger.debug(
                    f"Updated metrics for {spot.name} ({sessions.count()} sessions)"
                )

            except Exception as e:
                error_count += 1
                logger.error(f"Error updating metrics for spot {spot.name}: {str(e)}")

        logger.info(
            f"Session metrics update completed: {updated_count} updated, "
            f"{skipped_count} skipped, {error_count} errors"
        )

        return {
            "status": "completed",
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "error_count": error_count,
            "total_spots": spots.count(),
        }

    except Exception as e:
        logger.error(f"Error in session metrics update: {str(e)}")
        return {"status": "error", "message": str(e)}


@shared_task
def update_spot_session_metrics_single(spot_id):
    """Update session-based metrics for a single surf spot.

    This task is useful for updating metrics when a new session is added
    or when weather data is updated for a specific spot.

    Args:
        spot_id (int): ID of the SurfSpot to update

    Returns:
        dict: Status and details of the update operation

    """
    try:
        from surf.models import SurfSpot
        from weather.models import WeatherData

        spot = SurfSpot.objects.get(id=spot_id)
        logger.info(f"Updating session metrics for spot: {spot.name}")

        # Get all sessions for this spot
        sessions = spot.sessions.all()

        if not sessions.exists():
            return {
                "status": "skipped",
                "spot_id": spot_id,
                "message": "No sessions found",
            }

        # Collect min/max values for each session
        session_swell_direction_mins = []
        session_swell_direction_maxs = []
        session_swell_size_mins = []
        session_swell_size_maxs = []
        session_swell_wave_period_mins = []
        session_swell_wave_period_maxs = []
        session_wind_direction_mins = []
        session_wind_direction_maxs = []
        session_wind_speed_mins = []
        session_wind_speed_maxs = []

        for session in sessions:
            # Get all weather data that overlaps with the session duration
            # Weather data is stored hourly, so we get all hourly records
            # that fall within the session time window
            session_start = session.datetime
            session_end = (
                session.datetime + session.elapsed_time
                if session.elapsed_time
                else session.datetime + timedelta(hours=1)
            )

            # Expand window by 1 hour on each side to catch boundary conditions
            time_window_start = session_start - timedelta(hours=1)
            time_window_end = session_end + timedelta(hours=1)

            weather_data_list = WeatherData.objects.filter(
                surfspot=spot,
                datetime__gte=time_window_start,
                datetime__lte=time_window_end,
            ).order_by("datetime")

            if not weather_data_list.exists():
                continue

            # Extract all values from weather data during the session
            swell_directions = [
                w.swell_wave_direction
                for w in weather_data_list
                if w.swell_wave_direction is not None
            ]
            swell_sizes = [
                w.swell_wave_height
                for w in weather_data_list
                if w.swell_wave_height is not None
            ]
            swell_wave_periods = [
                w.swell_wave_period
                for w in weather_data_list
                if w.swell_wave_period is not None
            ]
            wind_directions = [
                w.wind_direction
                for w in weather_data_list
                if w.wind_direction is not None
            ]
            wind_speeds = [
                w.wind_speed for w in weather_data_list if w.wind_speed is not None
            ]

            # Calculate min/max for this session from all weather data points
            if swell_directions:
                session_swell_direction_mins.append(min(swell_directions))
                session_swell_direction_maxs.append(max(swell_directions))

            if swell_sizes:
                session_swell_size_mins.append(min(swell_sizes))
                session_swell_size_maxs.append(max(swell_sizes))

            if swell_wave_periods:
                session_swell_wave_period_mins.append(min(swell_wave_periods))
                session_swell_wave_period_maxs.append(max(swell_wave_periods))

            if wind_directions:
                session_wind_direction_mins.append(min(wind_directions))
                session_wind_direction_maxs.append(max(wind_directions))

            if wind_speeds:
                session_wind_speed_mins.append(min(wind_speeds))
                session_wind_speed_maxs.append(max(wind_speeds))

        # Check if we have any session data
        if not any(
            [
                session_swell_direction_mins,
                session_swell_size_mins,
                session_wind_direction_mins,
                session_wind_speed_mins,
            ]
        ):
            return {
                "status": "skipped",
                "spot_id": spot_id,
                "message": "No weather data for sessions",
            }

        # Calculate average of min/max values across all sessions
        if session_swell_direction_mins:
            spot.session_swell_direction_min_avg = sum(
                session_swell_direction_mins
            ) / len(session_swell_direction_mins)
        if session_swell_direction_maxs:
            spot.session_swell_direction_max_avg = sum(
                session_swell_direction_maxs
            ) / len(session_swell_direction_maxs)

        if session_swell_size_mins:
            spot.session_swell_size_min_avg = sum(session_swell_size_mins) / len(
                session_swell_size_mins
            )
        if session_swell_size_maxs:
            spot.session_swell_size_max_avg = sum(session_swell_size_maxs) / len(
                session_swell_size_maxs
            )

        if session_swell_wave_period_mins:
            spot.session_swell_wave_period_min_avg = sum(
                session_swell_wave_period_mins
            ) / len(session_swell_wave_period_mins)
        if session_swell_wave_period_maxs:
            spot.session_swell_wave_period_max_avg = sum(
                session_swell_wave_period_maxs
            ) / len(session_swell_wave_period_maxs)

        if session_wind_direction_mins:
            spot.session_wind_direction_min_avg = sum(
                session_wind_direction_mins
            ) / len(session_wind_direction_mins)
        if session_wind_direction_maxs:
            spot.session_wind_direction_max_avg = sum(
                session_wind_direction_maxs
            ) / len(session_wind_direction_maxs)

        if session_wind_speed_mins:
            spot.session_wind_speed_min_avg = sum(session_wind_speed_mins) / len(
                session_wind_speed_mins
            )
        if session_wind_speed_maxs:
            spot.session_wind_speed_max_avg = sum(session_wind_speed_maxs) / len(
                session_wind_speed_maxs
            )

        spot.save()

        logger.info(
            f"Successfully updated metrics for {spot.name} ({sessions.count()} sessions)"
        )

        return {
            "status": "success",
            "spot_id": spot_id,
            "spot_name": spot.name,
            "total_sessions": sessions.count(),
        }

    except SurfSpot.DoesNotExist:
        logger.error(f"Spot {spot_id} does not exist")
        return {"status": "error", "spot_id": spot_id, "message": "Spot not found"}
    except Exception as e:
        logger.error(f"Error updating metrics for spot {spot_id}: {str(e)}")
        return {"status": "error", "spot_id": spot_id, "message": str(e)}
