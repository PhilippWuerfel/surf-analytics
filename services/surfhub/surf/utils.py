import csv
import io
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from timezonefinder import TimezoneFinder

from .models import SurfSession, SurfSpot

User = get_user_model()

_tf = None  # lazy singleton — TimezoneFinder loads ~40MB of shapefiles on init


def get_spot_timezone(spot) -> ZoneInfo:
    """Derive timezone from spot coordinates. Falls back to UTC."""
    global _tf
    if not (spot.latitude and spot.longitude):
        return ZoneInfo("UTC")
    if _tf is None:
        _tf = TimezoneFinder()
    tz_name = _tf.timezone_at(lat=float(spot.latitude), lng=float(spot.longitude))
    return ZoneInfo(tz_name) if tz_name else ZoneInfo("UTC")


def localize_to_utc(naive_dt, spot):
    """Convert a naive local datetime to UTC using the spot's timezone.

    Forms submit datetimes in the spot's local timezone. This strips any
    existing tzinfo (treating it as naive), attaches the spot timezone,
    and converts to UTC for storage.
    """
    spot_tz = get_spot_timezone(spot)
    naive = naive_dt.replace(tzinfo=None)
    return naive.replace(tzinfo=spot_tz).astimezone(ZoneInfo("UTC"))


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
                with transaction.atomic():
                    create_session_from_activity_for_spot(user, activity_data, spot)
                results["sessions_created"] += 1
            except IntegrityError:
                # Duplicate session (violates unique_together constraint)
                if update_mode:
                    # Try to update the existing session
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
                            session_title = activity_data.get("title", "Unknown")
                            session_date = activity_data.get("datetime")
                            date_str = (
                                session_date.strftime("%Y-%m-%d %H:%M")
                                if session_date
                                else "Unknown date"
                            )
                            # Format changes for display
                            change_desc = ", ".join(
                                [f"{field}" for field in changes.keys()]
                            )
                            results["update_info"].append(
                                f"'{session_title}' on {date_str} ({change_desc})"
                            )
                        else:
                            # No changes needed - truly identical
                            results["sessions_skipped"] += 1
                            session_title = activity_data.get("title", "Unknown")
                            session_date = activity_data.get("datetime")
                            date_str = (
                                session_date.strftime("%Y-%m-%d %H:%M")
                                if session_date
                                else "Unknown date"
                            )
                            results["duplicate_info"].append(
                                f"'{session_title}' on {date_str}"
                            )
                    except SurfSession.DoesNotExist:
                        results["errors"].append(
                            f"Could not find session to update: '{activity_data.get('title', 'Unknown')}'"
                        )
                else:
                    # Skip duplicate without updating
                    results["sessions_skipped"] += 1
                    session_title = activity_data.get("title", "Unknown")
                    session_date = activity_data.get("datetime")
                    date_str = (
                        session_date.strftime("%Y-%m-%d %H:%M")
                        if session_date
                        else "Unknown date"
                    )
                    results["duplicate_info"].append(f"'{session_title}' on {date_str}")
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
