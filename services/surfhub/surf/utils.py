from zoneinfo import ZoneInfo

from django.core.paginator import Paginator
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


def format_local_datetime(utc_dt, tz):
    """Format a UTC datetime as local datetime-local string for HTML inputs."""
    return utc_dt.astimezone(tz).strftime("%Y-%m-%dT%H:%M")


def paginate_queryset(queryset, request, page_size):
    """Paginate a queryset and return (page_obj, pagination context dict).

    The context dict contains: has_next, next_page, query_string.
    """
    paginator = Paginator(queryset, page_size)
    page_obj = paginator.get_page(request.GET.get("page", 1))

    query_params = request.GET.copy()
    query_params.pop("page", None)
    query_string = query_params.urlencode()

    return page_obj, {
        "has_next": page_obj.has_next(),
        "next_page": page_obj.next_page_number() if page_obj.has_next() else None,
        "query_string": query_string,
    }
