"""Background tasks for weather data processing."""

import logging
from datetime import timedelta

import sentry_sdk
from celery import shared_task
from django.conf import settings
from django.utils import timezone

from .services import WeatherServiceManager

logger = logging.getLogger(__name__)

MAX_DAYS_PER_REQUEST = 14  # StormGlass allows up to 14 days per request


@shared_task(bind=True, max_retries=2, default_retry_delay=120)
def fetch_forecast_for_spot(self, spot_id, hours=168):
    """Fetch forecast data for a surf spot.

    Fetches and caches 7-day forecast data for a specific surf spot.
    Retries up to 2 times (at 2min intervals) on transient API failures.

    Args:
        self: Celery task instance (bound task)
        spot_id (int): ID of the SurfSpot to fetch forecast for
        hours (int): Number of hours of forecast to fetch (default 168 for 7 days)

    Returns:
        dict: Status and details of the forecast fetch operation

    """
    try:
        from surf.models import SurfSpot

        spot = SurfSpot.objects.get(id=spot_id)
        logger.info(f"Fetching forecast for spot: {spot.name}")

        weather_service = WeatherServiceManager()
        saved_count = weather_service.fetch_and_save_forecast(spot, hours=hours)

        logger.info(
            f"Successfully fetched forecast for spot {spot.name} ({saved_count} hours)"
        )
        return {
            "status": "success",
            "spot_id": spot_id,
            "spot_name": spot.name,
            "forecast_hours": saved_count,
        }

    except SurfSpot.DoesNotExist:
        logger.error(f"Spot {spot_id} does not exist")
        return {"status": "error", "spot_id": spot_id, "message": "Spot not found"}
    except Exception as e:
        logger.error(f"Error fetching forecast for spot {spot_id}: {e}")
        raise self.retry(exc=e) from e


FORECAST_DELAY_SECONDS = (
    2  # Delay between per-spot forecast fetches to avoid API throttling
)


@shared_task
def update_spot_forecasts():
    """Dispatch forecast fetch tasks for all surf spots with staggered delays.

    Orchestrator task run periodically (every three hours). Dispatches individual
    fetch_forecast_for_spot tasks with incremental countdown to avoid bursting
    the Open-Meteo API.

    Returns:
        dict: Number of tasks dispatched

    """
    try:
        from surf.models import SurfSpot

        spots = SurfSpot.objects.all()
        spot_ids = list(spots.values_list("id", flat=True))

        for i, spot_id in enumerate(spot_ids):
            fetch_forecast_for_spot.apply_async(
                args=[spot_id],
                countdown=i * FORECAST_DELAY_SECONDS,
            )

        logger.info(
            f"Dispatched {len(spot_ids)} forecast fetch tasks "
            f"(~{len(spot_ids) * FORECAST_DELAY_SECONDS}s total spread)"
        )

        return {
            "status": "dispatched",
            "tasks_created": len(spot_ids),
        }

    except Exception as e:
        sentry_sdk.capture_exception(e)
        logger.error(f"Error dispatching forecast updates: {e}")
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

            # Step 3: Check each session date for sufficient hourly weather data
            for session_date in session_dates:
                # Require >= 12 hourly rows (half a day) to consider a date covered.
                # A single midnight row (from StormGlass fetch boundary) is not enough
                # for matching sessions that occur during the day.
                weather_count = WeatherData.objects.filter(
                    surfspot=spot, datetime__date=session_date
                ).count()

                if weather_count < 12:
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

        # Check if we already have sufficient data for each date in the range
        # Must match the >= 12 threshold used in analyze_historical_data_gaps
        from datetime import timedelta

        all_dates_covered = True
        current = start_date
        while current <= end_date:
            day_count = WeatherData.objects.filter(
                surfspot=spot, datetime__date=current
            ).count()
            if day_count < 12:
                all_dates_covered = False
                break
            current += timedelta(days=1)

        if all_dates_covered:
            logger.info(
                f"Sufficient weather data already exists for {spot.name} ({date_range_str})"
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


# --- Tide tasks ---

TIDE_DELAY_SECONDS = 1  # Stagger between per-spot tide prediction tasks
TIDE_EXTRACTION_DELAY_SECONDS = 30  # Stagger between per-spot extraction tasks (heavy)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def extract_tide_for_spot(self, spot_id):
    """Extract FES2022b harmonic constants for a spot and store in TideConstituent.

    Storing new constants deletes the spot's existing predictions, which came
    from the previous constants. The next 8 days are recomputed right away;
    past session and spot-check dates are refilled by the daily backfill.
    """
    try:
        from django.db import transaction

        from surf.models import SurfSpot

        from .models import TideConstituent, TidePrediction
        from .tide import extract_constituents

        spot = SurfSpot.objects.get(id=spot_id)
        model_dir = getattr(settings, "TIDE_MODEL_DIR", "/data/fes2022b")

        logger.info("Extracting tide constituents for %s", spot.name)
        constants = extract_constituents(
            float(spot.latitude), float(spot.longitude), model_dir
        )

        with transaction.atomic():
            TideConstituent.objects.update_or_create(
                surfspot=spot,
                defaults={"data": constants},
            )
            deleted, _ = TidePrediction.objects.filter(surfspot=spot).delete()

        logger.info(
            "Stored %d tide constituents for %s, deleted %d stale predictions",
            len(constants),
            spot.name,
            deleted,
        )
        compute_tide_for_spot.delay(spot_id)
        return {
            "status": "success",
            "spot_id": spot_id,
            "constituents": len(constants),
        }

    except SurfSpot.DoesNotExist:
        logger.error("Spot %d not found for tide extraction", spot_id)
        return {"status": "error", "spot_id": spot_id, "message": "Spot not found"}
    except FileNotFoundError:
        logger.warning(
            "FES model files not available, skipping tide extraction for spot %d",
            spot_id,
        )
        return {
            "status": "skipped",
            "spot_id": spot_id,
            "message": "Model files not found",
        }
    except Exception as e:
        logger.error("Error extracting tide for spot %d: %s", spot_id, e)
        raise self.retry(exc=e) from e


@shared_task
def update_tide_predictions():
    """Dispatch tide prediction tasks for all spots with stored constituents."""
    from .models import TideConstituent

    spot_ids = list(TideConstituent.objects.values_list("surfspot_id", flat=True))

    for i, spot_id in enumerate(spot_ids):
        compute_tide_for_spot.apply_async(
            args=[spot_id],
            countdown=i * TIDE_DELAY_SECONDS,
        )

    logger.info("Dispatched tide prediction tasks for %d spots", len(spot_ids))
    return {"status": "dispatched", "tasks_created": len(spot_ids)}


def _predict_and_upsert_tide(spot, constituents, start_utc, days):
    """Predict tide heights and bulk upsert to TidePrediction. Returns count."""
    from .models import TidePrediction
    from .tide import predict_tide_heights

    predictions = predict_tide_heights(constituents, start_utc, days=days)

    objects = [
        TidePrediction(
            surfspot=spot,
            datetime=p["datetime"],
            height=p["height"],
            is_high=p["is_high"],
            is_low=p["is_low"],
        )
        for p in predictions
    ]

    TidePrediction.objects.bulk_create(
        objects,
        update_conflicts=True,
        unique_fields=["surfspot", "datetime"],
        update_fields=["height", "is_high", "is_low"],
    )

    return len(objects)


@shared_task(bind=True, max_retries=2, default_retry_delay=60)
def compute_tide_for_spot(self, spot_id, days=8):
    """Predict tide heights for a spot and store in TidePrediction."""
    try:
        from surf.models import SurfSpot

        from .models import TideConstituent

        spot = SurfSpot.objects.get(id=spot_id)

        try:
            constituents = spot.tide_constants.data
        except TideConstituent.DoesNotExist:
            logger.warning("No tide constituents for %s, skipping", spot.name)
            return {"status": "skipped", "spot_id": spot_id}

        now = timezone.now()
        start_utc = now.replace(hour=0, minute=0, second=0, microsecond=0)

        count = _predict_and_upsert_tide(spot, constituents, start_utc, days)

        logger.info(
            "Stored %d tide predictions for %s (%d days)", count, spot.name, days
        )
        return {"status": "success", "spot_id": spot_id, "predictions": count}

    except SurfSpot.DoesNotExist:
        logger.error("Spot %d not found for tide prediction", spot_id)
        return {"status": "error", "spot_id": spot_id}
    except Exception as e:
        logger.error("Error computing tide for spot %d: %s", spot_id, e)
        raise self.retry(exc=e) from e


TIDE_GRID_POINTS_PER_DAY = 24 * 6  # 10-minute grid, 00:00 to 23:50


def has_full_tide_day(spot_id, day):
    """Whether a spot has predictions for every 10-minute grid point of a UTC day.

    A one-day prediction also stores the next day's 00:00 point, so a day with
    only that row is not covered yet.
    """
    from datetime import UTC, datetime, timedelta

    from .models import TidePrediction

    start = datetime(day.year, day.month, day.day, tzinfo=UTC)
    return (
        TidePrediction.objects.filter(
            surfspot_id=spot_id,
            datetime__gte=start,
            datetime__lt=start + timedelta(days=1),
            datetime__minute__in=range(0, 60, 10),
            datetime__second=0,
        ).count()
        >= TIDE_GRID_POINTS_PER_DAY
    )


@shared_task
def compute_tide_for_date(spot_id, date_str):
    """Predict tide heights for a spot on a specific date.

    Pure math from stored harmonic constants — no external API calls.
    Idempotent: skips if the (spot, date) already has a full day of predictions.
    """
    from datetime import UTC, date, datetime

    from surf.models import SurfSpot

    from .models import TideConstituent

    target_date = date.fromisoformat(date_str)

    try:
        spot = SurfSpot.objects.get(id=spot_id)
    except SurfSpot.DoesNotExist:
        logger.error("Spot %d not found for tide backfill", spot_id)
        return {"status": "error", "spot_id": spot_id}

    try:
        constituents = spot.tide_constants.data
    except TideConstituent.DoesNotExist:
        return {"status": "skipped", "reason": "no_constituents"}

    if has_full_tide_day(spot_id, target_date):
        return {"status": "skipped", "reason": "already_exists"}

    start_utc = datetime(
        target_date.year, target_date.month, target_date.day, tzinfo=UTC
    )
    count = _predict_and_upsert_tide(spot, constituents, start_utc, days=1)

    logger.info(
        "Backfilled %d tide predictions for %s on %s", count, spot.name, date_str
    )
    return {"status": "success", "spot_id": spot_id, "predictions": count}


def _get_log_spot_dates():
    """Collect all (spot_id, date) pairs from sessions and spot checks."""
    from surf.models import SurfSession, SurfSpotCheck

    pairs = set()
    for spot_id, dt in SurfSession.objects.values_list("surfspot_id", "datetime"):
        pairs.add((spot_id, dt.date()))
    for spot_id, dt in SurfSpotCheck.objects.values_list("surfspot_id", "datetime"):
        pairs.add((spot_id, dt.date()))
    return pairs


@shared_task
def backfill_tide_predictions():
    """Compute historical tide predictions for all session and spot check dates.

    Finds (spot, date) pairs without a full day of tide data, computes
    predictions inline (pure math, ~10ms per day). Runs daily after forward
    predictions.
    """
    from collections import defaultdict
    from datetime import UTC, datetime

    from surf.models import SurfSpot

    from .models import TideConstituent

    # Group dates by spot, filtered to spots with constituents
    spots_with_tides = set(
        TideConstituent.objects.values_list("surfspot_id", flat=True)
    )
    dates_by_spot = defaultdict(set)
    for spot_id, d in _get_log_spot_dates():
        if spot_id in spots_with_tides:
            dates_by_spot[spot_id].add(d)

    computed = 0
    skipped = 0
    for spot_id, dates in dates_by_spot.items():
        spot = SurfSpot.objects.get(id=spot_id)
        constituents = spot.tide_constants.data

        for d in dates:
            if has_full_tide_day(spot_id, d):
                skipped += 1
                continue
            start_utc = datetime(d.year, d.month, d.day, tzinfo=UTC)
            _predict_and_upsert_tide(spot, constituents, start_utc, days=1)
            computed += 1

    logger.info(
        "Tide backfill complete: %d dates computed, %d skipped", computed, skipped
    )
    return {"status": "success", "computed": computed, "skipped": skipped}


@shared_task
def cleanup_old_tide_predictions():
    """Delete old tide predictions, preserving dates with sessions/checks."""
    from django.db.models import Q

    from .models import TidePrediction

    cutoff = timezone.now() - timedelta(days=2)
    cutoff_date = cutoff.date()

    # Only need to protect session/check dates that fall before cutoff
    old_preserve = {(sid, d) for sid, d in _get_log_spot_dates() if d < cutoff_date}

    qs = TidePrediction.objects.filter(datetime__lt=cutoff)
    if old_preserve:
        exclude_q = Q()
        for spot_id, d in old_preserve:
            exclude_q |= Q(surfspot_id=spot_id, datetime__date=d)
        qs = qs.exclude(exclude_q)

    deleted, _ = qs.delete()
    logger.info(
        "Deleted %d old tide predictions (preserved %d session/check dates)",
        deleted,
        len(old_preserve),
    )
    return {
        "status": "success",
        "deleted": deleted,
        "preserved_dates": len(old_preserve),
    }
