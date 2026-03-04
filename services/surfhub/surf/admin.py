from django.contrib import admin

from .models import SurfSession, SurfSpot, SurfSpotSessionStats


@admin.register(SurfSpot)
class SurfSpotAdmin(admin.ModelAdmin):
    list_display = ["name", "country", "latitude", "longitude", "created_at"]
    list_filter = ["country", "break_type"]
    search_fields = ["name", "description"]
    readonly_fields = ["latitude", "longitude", "created_at", "updated_at"]


@admin.register(SurfSession)
class SurfSessionAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "surfspot",
        "datetime",
        "crowd_rating",
        "surf_condition_rating",
        "personal_rating",
    ]
    list_filter = [
        "surfspot",
        "crowd_rating",
        "surf_condition_rating",
        "personal_rating",
        "datetime",
    ]
    search_fields = ["user__email", "surfspot__name", "comment"]
    readonly_fields = ["created_at", "updated_at"]
    date_hierarchy = "datetime"


@admin.register(SurfSpotSessionStats)
class SurfSpotSessionStatsAdmin(admin.ModelAdmin):
    list_display = ["spot", "sessions_count", "last_updated"]
    readonly_fields = ["last_updated"]
