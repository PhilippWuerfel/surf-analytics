from django.contrib import admin

from .models import Source, WeatherData


@admin.register(Source)
class SourceAdmin(admin.ModelAdmin):
    list_display = ["name", "created_at"]
    search_fields = ["name"]


@admin.register(WeatherData)
class WeatherDataAdmin(admin.ModelAdmin):
    list_display = [
        "surfspot",
        "source",
        "datetime",
        "wave_height",
        "wind_speed",
        "sea_level",
    ]
    list_filter = ["source", "surfspot", "datetime"]
    search_fields = ["surfspot__name"]
    readonly_fields = ["created_at"]
    date_hierarchy = "datetime"
