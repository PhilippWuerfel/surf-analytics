"""Background tasks for user management and notifications."""

import logging

import sentry_sdk
from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task
def send_user_notification(user_id, notification_type, data=None):
    """Send notifications to users about surf conditions or system updates.

    Args:
        user_id (int): ID of the user to notify
        notification_type (str): Type of notification ('surf_alert', 'system', etc.)
        data (dict): Additional data for the notification

    Returns:
        dict: Status of the notification sending

    """
    try:
        from .models import CustomUser

        user = CustomUser.objects.get(id=user_id)
        logger.info(f"Sending {notification_type} notification to user {user_id}")

        if notification_type == "surf_alert":
            return _send_surf_alert(user, data)
        elif notification_type == "system":
            return _send_system_notification(user, data)
        else:
            logger.warning(f"Unknown notification type: {notification_type}")
            return {
                "status": "error",
                "message": f"Unknown notification type: {notification_type}",
            }

    except CustomUser.DoesNotExist:
        logger.error(f"User {user_id} does not exist")
        return {"status": "error", "message": "User not found"}
    except Exception as e:
        sentry_sdk.capture_exception(e)
        logger.error(f"Error sending notification to user {user_id}: {str(e)}")
        return {"status": "error", "message": str(e)}


@shared_task
def process_user_analytics(user_id):
    """Process analytics for a specific user's surf sessions.

    This task analyzes user's surfing patterns, preferences,
    and performance to improve recommendations.

    Args:
        user_id (int): ID of the user to analyze

    Returns:
        dict: User analytics summary

    """
    try:
        from surf.models import SurfSession

        from .models import CustomUser

        user = CustomUser.objects.get(id=user_id)
        logger.info(f"Processing analytics for user {user_id}")

        # Get user's surf sessions
        sessions = SurfSession.objects.filter(user=user)

        if not sessions.exists():
            return {
                "status": "no_data",
                "user_id": user_id,
                "message": "No surf sessions found for user",
            }

        # Calculate basic analytics
        analytics = {
            "total_sessions": sessions.count(),
            "favorite_spots": _get_favorite_spots(sessions),
            "session_frequency": _calculate_session_frequency(sessions),
            "preferred_conditions": _analyze_preferred_conditions(sessions),
        }

        logger.info(
            f"Analytics processed for user {user_id}: {analytics['total_sessions']} sessions"
        )

        return {"status": "success", "user_id": user_id, "analytics": analytics}

    except CustomUser.DoesNotExist:
        logger.error(f"User {user_id} does not exist")
        return {"status": "error", "message": "User not found"}
    except Exception as e:
        sentry_sdk.capture_exception(e)
        logger.error(f"Error processing analytics for user {user_id}: {str(e)}")
        return {"status": "error", "message": str(e)}


@shared_task
def cleanup_inactive_users():
    """Clean up data for inactive users to maintain system performance.

    This task identifies users who haven't been active for a long time
    and performs cleanup operations on their data.

    Returns:
        dict: Summary of the cleanup operation

    """
    try:
        from datetime import timedelta

        from django.utils import timezone

        from .models import CustomUser

        # Find users inactive for more than 1 year
        cutoff_date = timezone.now() - timedelta(days=365)
        inactive_users = CustomUser.objects.filter(last_login__lt=cutoff_date)

        cleanup_count = 0
        for user in inactive_users:
            # Could perform various cleanup operations here
            # For now, just log the inactive users
            logger.info(f"Found inactive user: {user.email}")
            cleanup_count += 1

        logger.info(f"Identified {cleanup_count} inactive users for potential cleanup")

        return {
            "status": "success",
            "inactive_count": cleanup_count,
            "cutoff_date": cutoff_date.isoformat(),
        }

    except Exception as e:
        sentry_sdk.capture_exception(e)
        logger.error(f"Error in user cleanup: {str(e)}")
        return {"status": "error", "message": str(e)}


def _send_surf_alert(user, data):
    """Send surf condition alert to user."""
    try:
        spot_name = data.get("spot_name", "Unknown Spot")
        conditions = data.get("conditions", "Good surf conditions detected!")

        subject = f"🏄‍♂️ Surf Alert: {spot_name}"

        # In a real implementation, you'd send actual emails
        # For now, just log the notification
        logger.info(f"Would send surf alert to {user.email}: {subject}")
        logger.info(
            f"Message: Hi {user.first_name or user.email},\n\n{conditions}\n\nGet out there and surf!"
        )

        return {
            "status": "success",
            "notification_type": "surf_alert",
            "recipient": user.email,
        }

    except Exception as e:
        sentry_sdk.capture_exception(e)
        logger.error(f"Error sending surf alert: {str(e)}")
        return {"status": "error", "message": str(e)}


def _send_system_notification(user, data):
    """Send system notification to user."""
    try:
        subject = data.get("subject", "SurfHub Notification")
        message_content = data.get("message", "System notification")

        logger.info(f"Would send system notification to {user.email}: {subject}")
        logger.info(f"Message: {message_content}")

        return {
            "status": "success",
            "notification_type": "system",
            "recipient": user.email,
        }

    except Exception as e:
        sentry_sdk.capture_exception(e)
        logger.error(f"Error sending system notification: {str(e)}")
        return {"status": "error", "message": str(e)}


def _get_favorite_spots(sessions):
    """Get user's most frequently visited surf spots."""
    from collections import Counter

    spot_counts = Counter(session.surfspot.name for session in sessions)
    return [
        {"spot": spot, "count": count} for spot, count in spot_counts.most_common(5)
    ]


def _calculate_session_frequency(sessions):
    """Calculate how often the user surfs."""
    if not sessions:
        return 0

    first_session = sessions.order_by("datetime").first()
    last_session = sessions.order_by("datetime").last()

    if first_session.datetime.date() == last_session.datetime.date():
        return 1

    days_span = (last_session.datetime.date() - first_session.datetime.date()).days
    return round(sessions.count() / max(days_span, 1) * 30, 1)  # Sessions per month


def _analyze_preferred_conditions(sessions):
    """Analyze what conditions the user prefers based on their sessions."""
    # This would analyze weather data associated with user's sessions
    # For now, return a placeholder
    return {
        "preferred_wave_height": "Unknown",
        "preferred_wind_conditions": "Unknown",
        "preferred_time_of_day": "Unknown",
    }
