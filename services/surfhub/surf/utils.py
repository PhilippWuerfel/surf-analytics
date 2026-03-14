from zoneinfo import ZoneInfo

from timezonefinder import TimezoneFinder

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
