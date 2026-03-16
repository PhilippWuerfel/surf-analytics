"""Garmin CSV import pipeline — parsing, session creation, and updates."""

import csv
import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from ..models import SurfSession, SurfSpot
from ..utils import get_spot_timezone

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
    )

    return session


def update_session_garmin_data(
    session: SurfSession, activity_data: dict
) -> dict[str, tuple]:
    """Update existing session with new Garmin data, preserving user-entered fields.

    Updates only Garmin-sourced fields (session_time, distance, waves, etc.).
    Preserves user-entered fields (ratings, comments).

    Args:
        session: Existing SurfSession to update
        activity_data: Parsed activity data from CSV

    Returns:
        Dictionary of changed fields with (old_value, new_value) tuples

    """
    # Fields to update (Garmin data only)
    garmin_fields = {
        "title": activity_data.get("title"),
        "favorite": activity_data.get("favorite"),
        "distance": activity_data.get("distance"),
        "session_time": activity_data.get("session_time"),
        "elapsed_time": activity_data.get("elapsed_time"),
        "moving_time": activity_data.get("moving_time"),
        "avg_speed": activity_data.get("avg_speed"),
        "max_speed": activity_data.get("max_speed"),
        "total_waves": activity_data.get("total_waves"),
        "longest_wave": activity_data.get("longest_wave"),
        "surf_time": activity_data.get("surf_time"),
        "surf_distance": activity_data.get("surf_distance"),
        "avg_surf_speed": activity_data.get("avg_surf_speed"),
    }

    # Track changes for reporting
    changes = {}

    for field_name, new_value in garmin_fields.items():
        old_value = getattr(session, field_name)

        # Only update if value actually changed
        if old_value != new_value and new_value is not None:
            changes[field_name] = (old_value, new_value)
            setattr(session, field_name, new_value)

    # Save if there were changes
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


def _append_duplicate_info(results, activity_data):
    title = activity_data.get("title", "Unknown")
    dt = activity_data.get("datetime")
    date_str = dt.strftime("%Y-%m-%d %H:%M") if dt else "Unknown date"
    results["duplicate_info"].append(f"'{title}' on {date_str}")


def _append_change_info(results, activity_data, changes):
    title = activity_data.get("title", "Unknown")
    dt = activity_data.get("datetime")
    date_str = dt.strftime("%Y-%m-%d %H:%M") if dt else "Unknown date"
    change_desc = ", ".join(changes.keys())
    results["update_info"].append(f"'{title}' on {date_str} ({change_desc})")


def process_garmin_csv_upload_for_spot(
    user: User, csv_content: str, spot: "SurfSpot" = None, update_mode: bool = False
) -> dict:
    """Process Garmin CSV upload for a specific spot.

    Args:
        user: User uploading the CSV
        csv_content: CSV file content as string
        spot: SurfSpot to assign sessions to
        update_mode: If True, update existing sessions with new Garmin data

    Returns:
        Dictionary with results: success, sessions_created, sessions_updated, sessions_skipped, etc.

    """
    spot_tz = get_spot_timezone(spot) if spot else None
    parser = GarminCSVParser(csv_content, spot_timezone=spot_tz)
    results = {
        "success": True,
        "sessions_created": 0,
        "sessions_updated": 0,
        "sessions_skipped": 0,
        "duplicate_info": [],
        "update_info": [],
        "errors": [],
        "warnings": [],
    }

    try:
        # Process activities summary CSV
        activities = parser.parse_activities_csv()

        for activity_data in activities:
            try:
                # Check for near-duplicate before creating: same spot/user
                # within 5 minutes with matching Garmin fingerprint data.
                # This catches re-imports where the datetime differs by
                # seconds (e.g. manual entry vs raw Garmin timestamp).
                near_dup = _find_near_duplicate(user, spot, activity_data)
                if near_dup is not None:
                    if update_mode:
                        changes = update_session_garmin_data(near_dup, activity_data)
                        if changes:
                            results["sessions_updated"] += 1
                            _append_change_info(results, activity_data, changes)
                        else:
                            results["sessions_skipped"] += 1
                            _append_duplicate_info(results, activity_data)
                    else:
                        results["sessions_skipped"] += 1
                        _append_duplicate_info(results, activity_data)
                    continue

                with transaction.atomic():
                    create_session_from_activity_for_spot(user, activity_data, spot)
                results["sessions_created"] += 1
            except IntegrityError:
                # Exact duplicate (violates unique_together constraint)
                if update_mode:
                    try:
                        existing_session = SurfSession.objects.get(
                            user=user,
                            surfspot=spot,
                            datetime=activity_data.get("datetime"),
                        )
                        changes = update_session_garmin_data(
                            existing_session, activity_data
                        )
                        if changes:
                            results["sessions_updated"] += 1
                            _append_change_info(results, activity_data, changes)
                        else:
                            results["sessions_skipped"] += 1
                            _append_duplicate_info(results, activity_data)
                    except SurfSession.DoesNotExist:
                        results["errors"].append(
                            f"Could not find session to update: '{activity_data.get('title', 'Unknown')}'"
                        )
                else:
                    results["sessions_skipped"] += 1
                    _append_duplicate_info(results, activity_data)
            except Exception as e:
                results["errors"].append(
                    f"Error creating session for '{activity_data.get('title', 'Unknown')}': {str(e)}"
                )

        # Add summary of updates to warnings
        if results["sessions_updated"] > 0:
            update_list = ", ".join(results["update_info"][:5])  # Show first 5
            more_updates = (
                f" and {len(results['update_info']) - 5} more"
                if len(results["update_info"]) > 5
                else ""
            )
            results["warnings"].append(
                f"Updated {results['sessions_updated']} session(s) with new Garmin data: {update_list}{more_updates}"
            )

        # Add summary of duplicates to warnings
        if results["sessions_skipped"] > 0 and not update_mode:
            duplicate_list = ", ".join(results["duplicate_info"][:5])  # Show first 5
            more_dups = (
                f" and {len(results['duplicate_info']) - 5} more"
                if len(results["duplicate_info"]) > 5
                else ""
            )
            results["warnings"].append(
                f"Skipped {results['sessions_skipped']} duplicate session(s): {duplicate_list}{more_dups}"
            )
        elif results["sessions_skipped"] > 0 and update_mode:
            duplicate_list = ", ".join(results["duplicate_info"][:5])
            more_dups = (
                f" and {len(results['duplicate_info']) - 5} more"
                if len(results["duplicate_info"]) > 5
                else ""
            )
            results["warnings"].append(
                f"Skipped {results['sessions_skipped']} identical session(s) (no changes needed): {duplicate_list}{more_dups}"
            )

        # Add parser errors
        results["errors"].extend(parser.errors)

        if results["errors"]:
            results["success"] = False

    except Exception as e:
        results["success"] = False
        results["errors"].append(f"Processing error: {str(e)}")

    return results
