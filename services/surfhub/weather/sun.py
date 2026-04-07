from __future__ import annotations

from datetime import date, datetime
from typing import NamedTuple
from zoneinfo import ZoneInfo

from astral import LocationInfo
from astral.sun import sun


def get_sun_times(
    latitude: float, longitude: float, for_date: date | None = None
) -> dict[str, datetime]:
    """Calculate sunrise and sunset for given coordinates and date.

    Returns dict with timezone-aware 'sunrise' and 'sunset' datetimes (UTC).
    """
    if for_date is None:
        for_date = date.today()

    location = LocationInfo(latitude=latitude, longitude=longitude)
    s = sun(location.observer, date=for_date)
    return {"sunrise": s["sunrise"], "sunset": s["sunset"]}


class LocalSunTimes(NamedTuple):
    """Sunrise/sunset as fractional hours and formatted labels in local time."""

    sunrise_hour: float
    sunset_hour: float
    sunrise_label: str
    sunset_label: str


def get_sun_times_local(
    latitude: float, longitude: float, for_date: date, spot_tz: ZoneInfo
) -> LocalSunTimes:
    """Return sunrise/sunset as fractional hours and labels in spot timezone.

    Falls back to 6:00/20:00 if sun times are unavailable.
    """
    utc = get_sun_times(latitude, longitude, for_date)
    sr = utc["sunrise"].astimezone(spot_tz) if utc.get("sunrise") else None
    ss = utc["sunset"].astimezone(spot_tz) if utc.get("sunset") else None
    return LocalSunTimes(
        sunrise_hour=(sr.hour + sr.minute / 60) if sr else 6.0,
        sunset_hour=(ss.hour + ss.minute / 60) if ss else 20.0,
        sunrise_label=sr.strftime("%H:%M") if sr else "",
        sunset_label=ss.strftime("%H:%M") if ss else "",
    )
