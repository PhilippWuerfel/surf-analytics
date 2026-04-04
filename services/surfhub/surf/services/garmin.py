"""Garmin CSV import pipeline — parsing, session creation, and updates."""

import csv
import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model

from ..models import SurfSession, SurfSpot
from ..utils import get_spot_timezone
from .merge import TRACKING_FIELDS, find_overlapping_session, has_tracking_data

User = get_user_model()


class GarminCSVParser:
    """Parser for Garmin Connect CSV activity exports."""

    def __init__(self, csv_content: str, spot_timezone: ZoneInfo | None = None):
        """Initialize the CSV parser with content.

        Args:
            csv_content: Raw CSV string from Garmin export
            spot_timezone: Timezone of the surf spot. Garmin exports local time,
                so we need this to convert to true UTC. Falls back to UTC if None.

        """
        self.csv_content = csv_content
        self.spot_timezone = spot_timezone or ZoneInfo("UTC")
        self.errors = []

    def parse_activities_csv(self) -> list[dict]:
        """Parse Garmin activities CSV (summary format)."""
        try:
            reader = csv.DictReader(io.StringIO(self.csv_content))
            activities = []

            for row in reader:
                activity_data = self._extract_activity_data(row)
                if activity_data:
                    activities.append(activity_data)

            return activities

        except Exception as e:
            self.errors.append(f"CSV parsing error: {str(e)}")
            return []

    def _extract_activity_data(self, row: dict) -> dict | None:
        """Extract activity data from summary CSV row."""
        if row.get("Activity Type") != "Surfing":
            return None

        activity_data = {}

        # Basic info
        activity_data["title"] = row.get("Title", "").strip()
        activity_data["datetime"] = self._parse_datetime(row.get("Date"))
        activity_data["favorite"] = row.get("Favorite", "").lower() == "true"

        # Distance
        activity_data["distance"] = self._parse_float(row.get("Distance"))

        # Time data
        # Parse elapsed_time with strict validation
        try:
            activity_data["elapsed_time"] = self._parse_duration(
                row.get("Elapsed Time"), strict=True
            )
        except ValueError as e:
            session_info = f"'{activity_data.get('title', 'Unknown')}' on {row.get('Date', 'Unknown date')}"
            self.errors.append(
                f"Warning: Invalid Elapsed Time format for {session_info}: {str(e)}"
            )
            activity_data["elapsed_time"] = None

        # Parse session_time with strict validation
        try:
            session_time_value = row.get("Session Time") or row.get("session_time_surf")
            if session_time_value:
                activity_data["session_time"] = self._parse_duration(
                    session_time_value, strict=True
                )
            else:
                activity_data["session_time"] = None
        except ValueError as e:
            session_info = f"'{activity_data.get('title', 'Unknown')}' on {row.get('Date', 'Unknown date')}"
            self.errors.append(
                f"Warning: Invalid session_time format for {session_info}: {str(e)}"
            )
            activity_data["session_time"] = None

        activity_data["moving_time"] = self._parse_duration(row.get("Moving Time"))

        # Speed data
        activity_data["avg_speed"] = self._parse_float(row.get("Avg Speed"))
        activity_data["max_speed"] = self._parse_float(row.get("Max Speed"))

        # Surf-specific data
        activity_data["total_waves"] = self._parse_int(row.get("Total Waves"))
        activity_data["longest_wave"] = self._parse_int(row.get("Longest Wave"))
        activity_data["surf_time"] = self._parse_duration(row.get("Surf Time"))
        activity_data["surf_distance"] = self._parse_float(
            row.get("Total Surf Distance")
        )
        activity_data["avg_surf_speed"] = self._parse_float(row.get("Avg Surf Speed"))

        return activity_data

    def _parse_datetime(self, value: str) -> datetime | None:
        """Parse datetime string from CSV."""
        if not value:
            return None

        # Try common Garmin datetime formats
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%m/%d/%Y %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(value.strip(), fmt)
                # Garmin exports in local time — interpret as spot timezone, convert to UTC
                local_dt = dt.replace(tzinfo=self.spot_timezone)
                return local_dt.astimezone(ZoneInfo("UTC"))
            except ValueError:
                continue

        self.errors.append(f"Could not parse datetime: {value}")
        return None

    def _parse_duration(self, value: str, strict: bool = False) -> timedelta | None:
        """Parse duration string (HH:MM:SS, MM:SS, or M:SS,S).

        Args:
            value: Duration string to parse
            strict: If True, only accept HH:MM:SS format and raise ValueError on invalid format

        """
        if not value:
            if strict:
                raise ValueError(
                    f"Invalid duration format (expected HH:MM:SS): {value}"
                )
            return None

        try:
            # Handle German format with comma for sub-seconds
            value = value.strip().replace(",", ".")

            # Handle different time formats
            if ":" in value:
                parts = value.split(":")

                if len(parts) == 3:  # HH:MM:SS or HH:MM:SS.S
                    hours = int(parts[0])
                    minutes = int(parts[1])
                    seconds = float(parts[2])
                    return timedelta(hours=hours, minutes=minutes, seconds=seconds)
                elif len(parts) == 2 and not strict:  # MM:SS or MM:SS.S
                    minutes = int(parts[0])
                    seconds = float(parts[1])
                    return timedelta(minutes=minutes, seconds=seconds)
                elif len(parts) == 2 and strict:
                    raise ValueError(
                        f"Invalid duration format (expected HH:MM:SS): {value}"
                    )
            elif not strict:
                # Single number (seconds)
                seconds = float(value)
                return timedelta(seconds=seconds)
            else:
                raise ValueError(
                    f"Invalid duration format (expected HH:MM:SS): {value}"
                )

        except ValueError:
            if strict:
                raise
            self.errors.append(f"Could not parse duration: {value}")

        return None

    def _parse_float(self, value: str) -> float | None:
        """Parse float value with German decimal separator (comma)."""
        if not value or value.strip() == "":
            return None
        try:
            if "," in value:
                # Replace comma with dot for German decimal format
                normalized = value.strip().replace(",", ".")
            else:
                normalized = value.strip()
            return float(normalized)
        except ValueError:
            return None

    def _parse_int(self, value: str) -> int | None:
        """Parse integer value from CSV."""
        if not value or value.strip() == "":
            return None
        try:
            # Handle German decimal format first
            normalized = value.strip().replace(",", ".")
            return int(float(normalized))
        except ValueError:
            return None


def create_session_from_activity_for_spot(
    user: User, activity_data: dict, spot: SurfSpot
) -> SurfSession:
    """Create SurfSession from parsed activity data for a specific spot."""
    # Create session directly for the provided spot
    session = SurfSession.objects.create(
        user=user,
        surfspot=spot,
        datetime=activity_data.get("datetime") or datetime.now(),
        title=activity_data.get("title"),  # Keep original title without extraction
        favorite=activity_data.get("favorite", False),
        distance=activity_data.get("distance"),
        session_time=activity_data.get("session_time"),
        avg_speed=activity_data.get("avg_speed"),
        max_speed=activity_data.get("max_speed"),
        total_waves=activity_data.get("total_waves"),
        longest_wave=activity_data.get("longest_wave"),
        surf_time=activity_data.get("surf_time"),
        surf_distance=activity_data.get("surf_distance"),
        avg_surf_speed=activity_data.get("avg_surf_speed"),
        moving_time=activity_data.get("moving_time"),
        elapsed_time=activity_data.get("elapsed_time"),
        has_tracking_import=True,
    )

    return session


def update_session_tracking_data(
    session: SurfSession,
    activity_data: dict,
    update_datetime: datetime | None = None,
) -> dict[str, tuple]:
    """Update existing session with tracking data, preserving user-entered fields.

    Updates only tracking fields (session_time, distance, waves, etc.).
    Preserves user-entered fields (ratings, comments).

    Args:
        session: Existing SurfSession to update
        activity_data: Parsed activity data from CSV
        update_datetime: If provided, update the session's datetime to this value
            (used when merging with a manually logged session that has a rough timestamp)

    Returns:
        Dictionary of changed fields with (old_value, new_value) tuples

    """
    tracking_fields = {f: activity_data.get(f) for f in TRACKING_FIELDS}

    # Track changes for reporting
    changes = {}

    for field_name, new_value in tracking_fields.items():
        old_value = getattr(session, field_name)

        # Only update if value actually changed
        if old_value != new_value and new_value is not None:
            changes[field_name] = (old_value, new_value)
            setattr(session, field_name, new_value)

    # Update datetime if requested and no collision with another session
    if update_datetime is not None and session.datetime != update_datetime:
        collision = (
            SurfSession.objects.filter(
                user=session.user, surfspot=session.surfspot, datetime=update_datetime
            )
            .exclude(pk=session.pk)
            .exists()
        )
        if not collision:
            changes["datetime"] = (session.datetime, update_datetime)
            session.datetime = update_datetime

    # Mark as having tracking data
    if not session.has_tracking_import:
        session.has_tracking_import = True
        changes.setdefault("has_tracking_import", (False, True))

    if changes:
        session.save()

    return changes


_NEAR_DUPLICATE_MINUTES = 5


def _find_near_duplicate(user, spot, activity_data):
    """Find an existing session at the same spot within a time window.

    Returns the matching SurfSession or None.
    """
    activity_dt = activity_data.get("datetime")
    if activity_dt is None:
        return None

    window = timedelta(minutes=_NEAR_DUPLICATE_MINUTES)
    return (
        SurfSession.objects.filter(
            user=user,
            surfspot=spot,
            datetime__gte=activity_dt - window,
            datetime__lte=activity_dt + window,
        )
        .order_by("datetime")
        .first()
    )


def _activity_label(activity_data: dict) -> str:
    """Format activity title and date for user-facing messages."""
    title = activity_data.get("title", "Unknown")
    dt = activity_data.get("datetime")
    date_str = dt.strftime("%Y-%m-%d %H:%M") if dt else "Unknown date"
    return f"'{title}' on {date_str}"


def _process_single_activity(
    user, spot, activity_data: dict, update_mode: bool
) -> tuple[str, str]:
    """Process one CSV activity row. Returns (action, detail_str).

    Actions: "created", "updated", "merged", "skipped", "error".
    """
    label = _activity_label(activity_data)
    activity_dt = activity_data.get("datetime")

    # Tier 1: Near-duplicate (±5 min)
    near_dup = _find_near_duplicate(user, spot, activity_data)
    if near_dup is not None:
        if not has_tracking_data(near_dup):
            # Manual session → auto-merge tracking data into it
            changes = update_session_tracking_data(
                near_dup, activity_data, update_datetime=activity_dt
            )
            return ("merged", label) if changes else ("skipped", label)

        # Re-import: existing tracked session
        if not update_mode:
            return "skipped", label
        changes = update_session_tracking_data(near_dup, activity_data)
        if changes:
            change_desc = ", ".join(changes.keys())
            return "updated", f"{label} ({change_desc})"
        return "skipped", label

    # Tier 2: Overlapping manual session (rough timestamp within activity range)
    activity_duration = activity_data.get("elapsed_time") or activity_data.get(
        "session_time"
    )
    overlap = find_overlapping_session(user, spot, activity_dt, activity_duration)
    if overlap is not None and not has_tracking_data(overlap):
        changes = update_session_tracking_data(
            overlap, activity_data, update_datetime=activity_dt
        )
        return ("merged", label) if changes else ("skipped", label)

    # Tier 3: Create new session
    create_session_from_activity_for_spot(user, activity_data, spot)
    return "created", label


def _build_warning_summary(count: int, details: list[str], template: str) -> str:
    """Build a truncated warning summary from a list of detail strings."""
    shown = ", ".join(details[:5])
    more = f" and {len(details) - 5} more" if len(details) > 5 else ""
    return template.format(count=count, details=f"{shown}{more}")


def process_garmin_csv_upload_for_spot(
    user: User, csv_content: str, spot: "SurfSpot" = None, update_mode: bool = False
) -> dict:
    """Process Garmin CSV upload for a specific spot.

    Returns dict with counts (sessions_created/updated/merged/skipped),
    detail lists, warnings, and errors.
    """
    spot_tz = get_spot_timezone(spot) if spot else None
    parser = GarminCSVParser(csv_content, spot_timezone=spot_tz)
    results = {
        "success": True,
        "sessions_created": 0,
        "sessions_updated": 0,
        "sessions_merged": 0,
        "sessions_skipped": 0,
        "duplicate_info": [],
        "update_info": [],
        "merge_info": [],
        "errors": [],
        "warnings": [],
    }

    try:
        for activity_data in parser.parse_activities_csv():
            try:
                action, detail = _process_single_activity(
                    user, spot, activity_data, update_mode
                )
            except Exception as e:
                action, detail = (
                    "error",
                    (
                        f"Error creating session for "
                        f"'{activity_data.get('title', 'Unknown')}': {e}"
                    ),
                )

            if action == "created":
                results["sessions_created"] += 1
            elif action == "updated":
                results["sessions_updated"] += 1
                results["update_info"].append(detail)
            elif action == "merged":
                results["sessions_merged"] += 1
                results["merge_info"].append(detail)
            elif action == "skipped":
                results["sessions_skipped"] += 1
                results["duplicate_info"].append(detail)
            elif action == "error":
                results["errors"].append(detail)

        # Build warning summaries
        summaries = [
            (
                "sessions_merged",
                "merge_info",
                "Merged {count} session(s) with existing manually logged sessions: {details}",
            ),
            (
                "sessions_updated",
                "update_info",
                "Updated {count} session(s) with new smartwatch data: {details}",
            ),
        ]
        for count_key, info_key, template in summaries:
            if results[count_key] > 0:
                results["warnings"].append(
                    _build_warning_summary(
                        results[count_key], results[info_key], template
                    )
                )

        if results["sessions_skipped"] > 0:
            skip_template = (
                "Skipped {count} identical session(s) (no changes needed): {details}"
                if update_mode
                else "Skipped {count} duplicate session(s): {details}"
            )
            results["warnings"].append(
                _build_warning_summary(
                    results["sessions_skipped"],
                    results["duplicate_info"],
                    skip_template,
                )
            )

        results["errors"].extend(parser.errors)
        if results["errors"]:
            results["success"] = False

    except Exception as e:
        results["success"] = False
        results["errors"].append(f"Processing error: {e}")

    return results
