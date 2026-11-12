"""Session overlap detection and auto-merge for complementary session data."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import TYPE_CHECKING

from ..models import SurfSession

if TYPE_CHECKING:
    from ..models import SurfSpot, User


# Fields populated by smartwatch tracking (Garmin, Apple Watch, etc.)
TRACKING_FIELDS = {
    "title",
    "favorite",
    "distance",
    "session_time",
    "elapsed_time",
    "moving_time",
    "avg_speed",
    "max_speed",
    "total_waves",
    "longest_wave",
    "surf_time",
    "surf_distance",
    "avg_surf_speed",
}


def has_tracking_data(session: SurfSession) -> bool:
    """Check if a session has smartwatch tracking data imported."""
    return session.has_tracking_import


def find_overlapping_session(
    user: User,
    spot: SurfSpot,
    start_dt: datetime,
    duration: timedelta | None = None,
    exclude_id: int | None = None,
) -> SurfSession | None:
    """Find an existing session whose time range overlaps with the given time.

    Overlap is detected when:
    - The given start_dt equals a candidate's datetime
    - OR the given start_dt falls within a candidate's [datetime, datetime + elapsed_time]
    - OR a candidate's datetime falls within [start_dt, start_dt + duration]

    Returns the overlapping session or None.
    """
    if start_dt is None:
        return None

    qs = SurfSession.objects.filter(user=user, surfspot=spot)
    if exclude_id is not None:
        qs = qs.exclude(id=exclude_id)

    candidates = list(qs.order_by("datetime"))

    for candidate in candidates:
        if _sessions_overlap(start_dt, duration, candidate):
            return candidate

    return None


def _sessions_overlap(
    start_dt: datetime,
    duration: timedelta | None,
    candidate: SurfSession,
) -> bool:
    """Check if a time range overlaps with a candidate session."""
    c_start = candidate.datetime
    c_duration = candidate.elapsed_time or candidate.session_time

    # Identical start times always collide, even without any duration
    if c_start == start_dt:
        return True

    # Check if start_dt falls within candidate's range
    if c_duration is not None:
        c_end = c_start + c_duration
        if c_start <= start_dt <= c_end:
            return True

    # Check if candidate's start falls within our range
    if duration is not None:
        end_dt = start_dt + duration
        if start_dt <= c_start <= end_dt:
            return True

    return False
