"""Background tasks for surf session analytics."""

import logging
from datetime import timedelta

from celery import shared_task

logger = logging.getLogger(__name__)

# Weather fields to extract and their corresponding stats field prefixes
_WEATHER_FIELD_MAP = {
    "swell_wave_direction": "swell_direction",
    "swell_wave_height": "swell_size",
    "swell_wave_period": "swell_wave_period",
    "wind_direction": "wind_direction",
    "wind_speed": "wind_speed",
}


def _collect_session_weather_stats(spot, user):
    """Collect per-session min/max weather values for a spot+user.

    Returns a dict with keys like 'swell_direction_mins', 'swell_direction_maxs'.
    Each value is a list of per-session min/max values.
    Returns None if no usable data found.
    """
    from weather.models import WeatherData

    sessions = spot.sessions.filter(user=user)
    if not sessions.exists():
        return None

    # Initialize collection lists for each metric
    stats = {}
    for prefix in _WEATHER_FIELD_MAP.values():
        stats[f"{prefix}_mins"] = []
        stats[f"{prefix}_maxs"] = []

    sessions_with_data = 0

    for session in sessions:
        session_start = session.datetime
        session_end = (
            session.datetime + session.elapsed_time
            if session.elapsed_time
            else session.datetime + timedelta(hours=1)
        )

        # +/- 1 hour buffer around session window
        weather_data_list = WeatherData.objects.filter(
            surfspot=spot,
            datetime__gte=session_start - timedelta(hours=1),
            datetime__lte=session_end + timedelta(hours=1),
        ).order_by("datetime")

        if not weather_data_list.exists():
            continue

        session_had_data = False
        for weather_field, stats_prefix in _WEATHER_FIELD_MAP.items():
            values = [
                getattr(w, weather_field)
                for w in weather_data_list
                if getattr(w, weather_field) is not None
            ]
            if values:
                stats[f"{stats_prefix}_mins"].append(min(values))
                stats[f"{stats_prefix}_maxs"].append(max(values))
                session_had_data = True

        if session_had_data:
            sessions_with_data += 1

    # Check if we collected any data at all
    has_data = any(stats[k] for k in stats)
    if not has_data:
        return None

    stats["_sessions_with_data"] = sessions_with_data
    return stats


def _compute_stats_defaults(stats):
    """Compute avg and true min/max from collected per-session stats.

    Returns a dict suitable for SurfSpotSessionStats.objects.update_or_create defaults.
    """
    defaults = {"sessions_count": stats["_sessions_with_data"]}

    for prefix in _WEATHER_FIELD_MAP.values():
        mins = stats[f"{prefix}_mins"]
        maxs = stats[f"{prefix}_maxs"]

        defaults[f"{prefix}_avg_min"] = sum(mins) / len(mins) if mins else None
        defaults[f"{prefix}_avg_max"] = sum(maxs) / len(maxs) if maxs else None
        defaults[f"{prefix}_true_min"] = min(mins) if mins else None
        defaults[f"{prefix}_true_max"] = max(maxs) if maxs else None

    return defaults


@shared_task
def update_spot_session_stats() -> dict:
    """Update session-based stats for all spot+user combinations.

    Calculates avg min/max and true min/max for swell and wind conditions
    across each user's sessions at each spot, storing results in SurfSpotSessionStats.
    """
    try:
        from django.contrib.auth import get_user_model

        from surf.models import SurfSession, SurfSpot, SurfSpotSessionStats

        user_model = get_user_model()

        logger.info("Starting session metrics update for all spots")

        # Find all unique (spot, user) pairs that have sessions
        spot_user_pairs = SurfSession.objects.values_list(
            "surfspot_id", "user_id"
        ).distinct()

        updated_count = 0
        skipped_count = 0
        error_count = 0
        first_error = None

        for spot_id, user_id in spot_user_pairs:
            try:
                spot = SurfSpot.objects.get(id=spot_id)
                user = user_model.objects.get(id=user_id)

                stats = _collect_session_weather_stats(spot, user)
                if stats is None:
                    skipped_count += 1
                    continue

                defaults = _compute_stats_defaults(stats)
                SurfSpotSessionStats.objects.update_or_create(
                    spot=spot, user=user, defaults=defaults
                )
                updated_count += 1

            except (SurfSpot.DoesNotExist, user_model.DoesNotExist):
                # A record may be deleted after the batch was selected.
                skipped_count += 1
            except Exception as e:
                first_error = first_error or e
                error_count += 1
                logger.error(
                    f"Error updating metrics for spot={spot_id} user={user_id}: {e}"
                )

        logger.info(
            f"Session metrics update completed: {updated_count} updated, "
            f"{skipped_count} skipped, {error_count} errors"
        )

        if first_error is not None:
            # Finish independent pairs, but expose one task failure to Celery/Sentry.
            raise first_error

        return {
            "status": "completed",
            "updated_count": updated_count,
            "skipped_count": skipped_count,
            "error_count": error_count,
            "total_pairs": len(spot_user_pairs),
        }

    except Exception as e:
        logger.error(f"Error in session metrics update: {str(e)}")
        raise


@shared_task
def update_spot_session_stats_single(spot_id: int) -> dict:
    """Update session-based stats for a single surf spot (all users)."""
    try:
        from django.contrib.auth import get_user_model

        from surf.models import SurfSession, SurfSpot, SurfSpotSessionStats

        user_model = get_user_model()

        spot = SurfSpot.objects.get(id=spot_id)
        logger.info(f"Updating session metrics for spot: {spot.name}")

        # Find all users with sessions at this spot
        user_ids = (
            SurfSession.objects.filter(surfspot=spot)
            .values_list("user_id", flat=True)
            .distinct()
        )

        updated_count = 0
        for user_id in user_ids:
            try:
                user = user_model.objects.get(id=user_id)
            except user_model.DoesNotExist:
                continue
            stats = _collect_session_weather_stats(spot, user)
            if stats is None:
                continue

            defaults = _compute_stats_defaults(stats)
            SurfSpotSessionStats.objects.update_or_create(
                spot=spot, user=user, defaults=defaults
            )
            updated_count += 1

        logger.info(f"Updated metrics for {spot.name}: {updated_count} user(s)")
        return {
            "status": "success",
            "spot_id": spot_id,
            "spot_name": spot.name,
            "users_updated": updated_count,
        }

    except SurfSpot.DoesNotExist:
        logger.error(f"Spot {spot_id} does not exist")
        return {"status": "error", "spot_id": spot_id, "message": "Spot not found"}
    except Exception as e:
        logger.error(f"Error updating metrics for spot {spot_id}: {str(e)}")
        raise


@shared_task
def derive_all_preferences() -> dict:
    """Re-derive P25-P75 preference ranges for all opted-in user+spot pairs."""
    try:
        from surf.models import UserSurfSpotPreferences
        from surf.services.analytics import derive_spot_preferences

        prefs_qs = UserSurfSpotPreferences.objects.filter(
            auto_derive_preferences=True
        ).select_related("spot", "user")

        updated = skipped = errors = 0
        first_error = None
        for pref in prefs_qs:
            try:
                suggestions = derive_spot_preferences(pref.spot, pref.user)
                if suggestions is None:
                    skipped += 1
                    continue
                for field, value in suggestions.items():
                    setattr(pref, field, value)
                pref.save(update_fields=list(suggestions.keys()))
                updated += 1
            except Exception as e:
                first_error = first_error or e
                errors += 1
                logger.error(
                    f"Error deriving prefs for user={pref.user_id} "
                    f"spot={pref.spot_id}: {e}"
                )

        logger.info(
            f"Preference derivation: {updated} updated, "
            f"{skipped} skipped (insufficient data), {errors} errors"
        )
        if first_error is not None:
            raise first_error

        return {
            "status": "completed",
            "updated": updated,
            "skipped": skipped,
            "errors": errors,
        }

    except Exception as e:
        logger.error(f"Error in preference derivation: {e}")
        raise


@shared_task
def derive_all_weights() -> dict:
    """Write default scoring weights for all opted-in user+spot pairs.

    Today: writes DEFAULT_WEIGHTS. Future: replace body with data-driven computation.
    """
    try:
        from surf.models import UserSurfSpotPreferences
        from surf.services.scoring import DEFAULT_WEIGHTS

        weight_fields = {
            f"weight_{k}": round(v * 100) for k, v in DEFAULT_WEIGHTS.items()
        }

        updated = UserSurfSpotPreferences.objects.filter(
            auto_derive_weights=True
        ).update(**weight_fields)

        logger.info(f"Weight derivation: {updated} prefs updated with defaults")
        return {"status": "completed", "updated": updated}

    except Exception as e:
        logger.error(f"Error in weight derivation: {e}")
        raise
