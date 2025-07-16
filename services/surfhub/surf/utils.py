import csv
import io
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.utils import timezone

from .models import SurfRide, SurfSession, SurfSpot

User = get_user_model()


class GarminCSVParser:
    """Parser for Garmin Connect CSV activity exports"""

    def __init__(self, csv_content: str):
        self.csv_content = csv_content
        self.errors = []

    def parse_activities_csv(self) -> list[dict]:
        """Parse Garmin activities CSV (summary format)"""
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

    def parse_detailed_activity_csv(self) -> dict:
        """Parse detailed Garmin activity CSV (individual waves)"""
        try:
            reader = csv.DictReader(io.StringIO(self.csv_content))
            rows = list(reader)

            if not rows:
                raise ValueError("CSV file is empty")

            rides_data = []
            summary_data = None

            for row in rows:
                if row.get("Wave") == "Summary":
                    summary_data = self._extract_summary_data(row)
                else:
                    ride_data = self._extract_wave_data(row)
                    if ride_data:
                        rides_data.append(ride_data)

            return {
                "summary": summary_data,
                "rides": rides_data,
                "total_waves": len(rides_data),
            }

        except Exception as e:
            self.errors.append(f"Detailed CSV parsing error: {str(e)}")
            return None

    def _extract_activity_data(self, row: dict) -> dict | None:
        """Extract activity data from summary CSV row"""
        if row.get("Activity Type") != "Surfing":
            return None

        activity_data = {}

        # Basic info
        activity_data["title"] = row.get("Title", "").strip()
        activity_data["datetime"] = self._parse_datetime(row.get("Date"))
        activity_data["favorite"] = row.get("Favorite", "").lower() == "true"

        # Distance and calories
        activity_data["distance"] = self._parse_float_german(row.get("Distance"))
        activity_data["calories"] = self._parse_int(row.get("Calories"))

        # Time data
        activity_data["session_time"] = self._parse_duration(
            row.get("session_time_surf")
        )
        activity_data["moving_time"] = self._parse_duration(row.get("Moving Time"))
        activity_data["elapsed_time"] = self._parse_duration(row.get("Elapsed Time"))

        # Heart rate
        activity_data["avg_hr"] = self._parse_int(row.get("Avg HR"))
        activity_data["max_hr"] = self._parse_int(row.get("Max HR"))
        activity_data["aerobic_te"] = self._parse_float_german(row.get("Aerobic TE"))

        # Speed data
        activity_data["avg_speed"] = self._parse_float_german(row.get("Avg Speed"))
        activity_data["max_speed"] = self._parse_float_german(row.get("Max Speed"))

        # Surf-specific data
        activity_data["total_waves"] = self._parse_int(row.get("Total Waves"))
        activity_data["longest_wave"] = self._parse_int(row.get("Longest Wave"))
        activity_data["surf_time"] = self._parse_duration(row.get("Surf Time"))
        activity_data["surf_distance"] = self._parse_float_german(
            row.get("Total Surf Distance")
        )
        activity_data["avg_surf_speed"] = self._parse_float_german(
            row.get("Avg Surf Speed")
        )

        return activity_data

    def _extract_summary_data(self, row: dict) -> dict:
        """Extract summary data from detailed CSV"""
        return {
            "total_time": self._parse_duration(row.get("Time")),
            "total_distance": self._parse_int(row.get("Distance")),
            "max_speed": self._parse_float_german(row.get("Max Speed")),
            "avg_speed": self._parse_float_german(row.get("Avg Speed")),
        }

    def _extract_wave_data(self, row: dict) -> dict | None:
        """Extract individual wave data from detailed CSV"""
        wave_number = self._parse_int(row.get("Wave"))
        if not wave_number:
            return None

        return {
            "wave_number": wave_number,
            "time": self._parse_duration(row.get("Time")),
            "distance": self._parse_decimal(row.get("Distance")),
            "max_speed": self._parse_decimal_german(row.get("Max Speed")),
            "avg_speed": self._parse_decimal_german(row.get("Avg Speed")),
        }

    def _parse_datetime(self, value: str) -> datetime | None:
        """Parse datetime string from CSV"""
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
                # Make timezone-aware
                return timezone.make_aware(dt)
            except ValueError:
                continue

        self.errors.append(f"Could not parse datetime: {value}")
        return None

    def _parse_duration(self, value: str) -> timedelta | None:
        """Parse duration string (HH:MM:SS, MM:SS, or M:SS,S)"""
        if not value:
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
                elif len(parts) == 2:  # MM:SS or MM:SS.S
                    minutes = int(parts[0])
                    seconds = float(parts[1])
                    return timedelta(minutes=minutes, seconds=seconds)
            else:
                # Single number (seconds)
                seconds = float(value)
                return timedelta(seconds=seconds)

        except ValueError:
            self.errors.append(f"Could not parse duration: {value}")

        return None

    def _parse_float_german(self, value: str) -> float | None:
        """Parse float value with German decimal separator (comma)"""
        if not value or value.strip() == "":
            return None
        try:
            # Replace comma with dot for German decimal format
            normalized = value.strip().replace(",", ".")
            return float(normalized)
        except ValueError:
            return None

    def _parse_float(self, value: str) -> float | None:
        """Parse float value from CSV"""
        if not value or value.strip() == "":
            return None
        try:
            return float(value.strip())
        except ValueError:
            return None

    def _parse_int(self, value: str) -> int | None:
        """Parse integer value from CSV"""
        if not value or value.strip() == "":
            return None
        try:
            # Handle German decimal format first
            normalized = value.strip().replace(",", ".")
            return int(float(normalized))
        except ValueError:
            return None

    def _parse_decimal_german(self, value: str) -> Decimal | None:
        """Parse decimal value with German formatting"""
        if not value or value.strip() == "":
            return None
        try:
            # Replace comma with dot for German decimal format
            normalized = value.strip().replace(",", ".")
            return Decimal(normalized)
        except (ValueError, TypeError, InvalidOperation):
            return None

    def _parse_decimal(self, value: str) -> Decimal | None:
        """Parse decimal value from CSV"""
        if not value or value.strip() == "":
            return None
        try:
            return Decimal(str(value.strip()))
        except (ValueError, TypeError, InvalidOperation):
            return None


def extract_spot_name_from_title(title: str) -> str:
    """Extract surf spot name from Garmin activity title"""
    # Remove common suffixes like "Surfen", "Surfing"
    title = title.strip()

    # Common patterns to remove
    patterns_to_remove = [
        " Surfen",
        " Surfing",
        " Surf",
        " surfen",
        " surfing",
        " surf",
    ]

    for pattern in patterns_to_remove:
        if title.endswith(pattern):
            title = title[: -len(pattern)]
            break

    return title.strip()


def find_surfspot_by_name(name: str) -> SurfSpot | None:
    """Find surf spot by name (case-insensitive)"""
    return SurfSpot.objects.filter(name__iexact=name).first()


def find_or_create_surfspot(
    name: str, latitude: float = None, longitude: float = None
) -> SurfSpot:
    """Find existing surf spot by name or create new one"""

    # First try to find by exact name
    spot = find_surfspot_by_name(name)
    if spot:
        return spot

    # If coordinates provided, check for nearby spots (300m radius)
    if latitude and longitude:
        tolerance = 0.0027  # Approximately 300 meters

        existing_spots = SurfSpot.objects.filter(
            latitude__gte=latitude - tolerance,
            latitude__lte=latitude + tolerance,
            longitude__gte=longitude - tolerance,
            longitude__lte=longitude + tolerance,
        )

        if existing_spots.exists():
            return existing_spots.first()

    # Create new spot
    return SurfSpot.objects.create(
        name=name,
        latitude=latitude,
        longitude=longitude,
        description="Created from CSV upload",
    )


def create_session_from_activity(user: User, activity_data: dict) -> SurfSession:
    """Create SurfSession from parsed activity data"""

    # Extract surf spot name from title
    spot_name = extract_spot_name_from_title(activity_data.get("title", ""))

    # Find or create surf spot
    surfspot = find_or_create_surfspot(spot_name)

    # Create session
    session = SurfSession.objects.create(
        user=user,
        surfspot=surfspot,
        datetime=activity_data.get("datetime") or datetime.now(),
        title=activity_data.get("title"),
        favorite=activity_data.get("favorite", False),
        distance=activity_data.get("distance"),
        calories=activity_data.get("calories"),
        session_time=activity_data.get("session_time"),
        avg_hr=activity_data.get("avg_hr"),
        max_hr=activity_data.get("max_hr"),
        aerobic_te=activity_data.get("aerobic_te"),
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


def create_session_from_activity_for_spot(
    user: User, activity_data: dict, spot: SurfSpot
) -> SurfSession:
    """Create SurfSession from parsed activity data for a specific spot"""

    # Create session directly for the provided spot
    session = SurfSession.objects.create(
        user=user,
        surfspot=spot,
        datetime=activity_data.get("datetime") or datetime.now(),
        title=activity_data.get("title"),  # Keep original title without extraction
        favorite=activity_data.get("favorite", False),
        distance=activity_data.get("distance"),
        calories=activity_data.get("calories"),
        session_time=activity_data.get("session_time"),
        avg_hr=activity_data.get("avg_hr"),
        max_hr=activity_data.get("max_hr"),
        aerobic_te=activity_data.get("aerobic_te"),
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


def create_rides_from_detailed_csv(
    session: SurfSession, detailed_data: dict
) -> list[SurfRide]:
    """Create SurfRide objects from detailed CSV data"""

    rides = []
    rides_data = detailed_data.get("rides", [])

    for ride_data in rides_data:
        ride = SurfRide.objects.create(
            surfsession=session,
            wave_number=ride_data.get("wave_number"),
            time=ride_data.get("time"),
            distance=ride_data.get("distance"),
            max_speed=ride_data.get("max_speed"),
            avg_speed=ride_data.get("avg_speed"),
        )
        rides.append(ride)

    return rides


def process_garmin_csv_upload(
    user: User, csv_content: str, csv_type: str = "activities"
) -> dict:
    """Process Garmin CSV upload and create sessions/rides"""

    parser = GarminCSVParser(csv_content)
    results = {
        "success": True,
        "sessions_created": 0,
        "rides_created": 0,
        "errors": [],
        "warnings": [],
    }

    try:
        if csv_type == "activities":
            # Process activities summary CSV
            activities = parser.parse_activities_csv()

            for activity_data in activities:
                try:
                    create_session_from_activity(user, activity_data)
                    results["sessions_created"] += 1
                except Exception as e:
                    results["errors"].append(
                        f"Error creating session for '{activity_data.get('title', 'Unknown')}': {str(e)}"
                    )

        elif csv_type == "detailed":
            # Process detailed activity CSV (individual waves)
            detailed_data = parser.parse_detailed_activity_csv()

            if detailed_data:
                # This would need to be associated with an existing session
                # For now, we'll store this functionality for future use
                results["warnings"].append(
                    "Detailed CSV processing requires existing session - feature coming soon"
                )

        # Add parser errors
        results["errors"].extend(parser.errors)

        if results["errors"]:
            results["success"] = False

    except Exception as e:
        results["success"] = False
        results["errors"].append(f"Processing error: {str(e)}")

    return results


def process_garmin_csv_upload_for_spot(
    user: User, csv_content: str, csv_type: str = "activities", spot: "SurfSpot" = None
) -> dict:
    """Process Garmin CSV upload for a specific spot"""

    parser = GarminCSVParser(csv_content)
    results = {
        "success": True,
        "sessions_created": 0,
        "rides_created": 0,
        "errors": [],
        "warnings": [],
    }

    try:
        if csv_type == "activities":
            # Process activities summary CSV
            activities = parser.parse_activities_csv()

            for activity_data in activities:
                try:
                    create_session_from_activity_for_spot(user, activity_data, spot)
                    results["sessions_created"] += 1
                except Exception as e:
                    results["errors"].append(
                        f"Error creating session for '{activity_data.get('title', 'Unknown')}': {str(e)}"
                    )

        elif csv_type == "detailed":
            # Process detailed activity CSV (individual waves)
            detailed_data = parser.parse_detailed_activity_csv()

            if detailed_data:
                # This would need to be associated with an existing session
                # For now, we'll store this functionality for future use
                results["warnings"].append(
                    "Detailed CSV processing requires existing session - feature coming soon"
                )

        # Add parser errors
        results["errors"].extend(parser.errors)

        if results["errors"]:
            results["success"] = False

    except Exception as e:
        results["success"] = False
        results["errors"].append(f"Processing error: {str(e)}")

    return results
