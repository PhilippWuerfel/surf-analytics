from datetime import date, datetime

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
