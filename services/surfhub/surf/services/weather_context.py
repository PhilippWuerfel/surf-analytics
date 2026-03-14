"""Session/check weather context assembly."""

from datetime import timedelta

from weather.models import WeatherData


def get_hourly_weather(spot, dt, duration_hours=0):
    """Fetch hourly weather data around a datetime for a spot.

    Returns (session_weather, hourly_weather) where session_weather is the
    closest data point to dt, and hourly_weather is the full timeline.
    """
    # 1h before + duration + 1h after, capped at 5h total
    total_hours = 1 + duration_hours + 1
    if total_hours > 5:
        duration_hours = 3

    start_time = dt - timedelta(hours=1)
    end_time = dt + timedelta(hours=duration_hours + 1)

    weather_qs = WeatherData.objects.filter(
        surfspot=spot, datetime__range=(start_time, end_time)
    ).order_by("datetime")

    hourly_weather = []
    for wd in weather_qs:
        hourly_weather.append(
            {
                "datetime": wd.datetime,
                "primary_swell": {
                    "height": wd.swell_wave_height or 0,
                    "direction": wd.swell_wave_direction or 0,
                    "period": wd.swell_wave_period or 0,
                },
                "secondary_swell": {
                    "height": wd.secondary_swell_wave_height or 0,
                    "direction": wd.secondary_swell_wave_direction or 0,
                    "period": wd.secondary_swell_wave_period or 0,
                },
                "wind": {
                    "speed": wd.wind_speed or 0,
                    "direction": wd.wind_direction or 0,
                },
                "sea_level": wd.sea_level_height_msl or 0,
                "temperature": wd.air_temperature,
                "is_session_time": (
                    dt <= wd.datetime <= dt + timedelta(hours=duration_hours)
                ),
            }
        )

    closest = None
    if hourly_weather:
        closest = min(
            hourly_weather,
            key=lambda x: abs((x["datetime"] - dt).total_seconds()),
        )

    return closest, hourly_weather
