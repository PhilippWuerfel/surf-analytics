"""Session/check weather context assembly."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from ..utils import get_spot_timezone
from .forecast import get_forecast_day_context

if TYPE_CHECKING:
    from ..models import SurfSession, SurfSpotCheck


def _log_entry_detail_context(
    entry: SurfSession | SurfSpotCheck,
    context_key: str,
    highlight_label: str,
    duration_hours: float | None = None,
) -> dict[str, Any]:
    """Shared logic for session/check detail context assembly."""
    spot = entry.surfspot
    spot_tz = get_spot_timezone(spot)
    local_dt = entry.datetime.astimezone(spot_tz)
    start_hour = local_dt.hour + local_dt.minute / 60

    highlight = {
        "startHour": round(start_hour, 2),
        "endHour": round(min(24, start_hour + duration_hours), 2)
        if duration_hours
        else None,
        "color": "#ef4444",
        "label": highlight_label,
    }

    ctx = get_forecast_day_context(
        spot, local_dt.date().isoformat(), entry.user, highlights=[highlight]
    )

    return {context_key: entry, **ctx}


def get_session_detail_context(session: SurfSession) -> dict[str, Any]:
    """Assemble weather context for session detail page."""
    duration_hours = 2
    if hasattr(session, "elapsed_time") and session.elapsed_time:
        duration_hours = session.elapsed_time.total_seconds() / 3600

    return _log_entry_detail_context(
        session, "session", "Session", duration_hours=duration_hours
    )


def get_spot_check_detail_context(spot_check: SurfSpotCheck) -> dict[str, Any]:
    """Assemble weather context for spot check detail page."""
    return _log_entry_detail_context(spot_check, "spot_check", "Observation")
