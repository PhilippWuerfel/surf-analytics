from django.contrib import admin

from surf.models import Source, SurfRide, SurfSession, SurfSpot, WeatherData

# Register models
admin.site.register(SurfSpot)


class SurfSessionAdmin(admin.ModelAdmin):
    """
    Represents SurfSession model in django admin.
    """

    list_display = (
        "surfspot",
        "user",
        "favorite",
        "total_waves",
        "longest_wave",
    )


admin.site.register(SurfSession, SurfSessionAdmin)

admin.site.register(SurfRide)


class WeatherDataAdmin(admin.ModelAdmin):
    """
    Represents WeatherData model in django admin.
    """

    list_display = (
        "surfspot",
        "datetime",
        "sea_level",
        "swell_height",
        "swell_period",
        "swell_direction",
        # "air_temperature",
        # "wave_height",
        # "wave_period",
        # "wave_direction",
        "wind_direction",
        "wind_speed",
        "source",
    )


admin.site.register(WeatherData, WeatherDataAdmin)

admin.site.register(Source)
