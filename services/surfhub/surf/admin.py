from django.contrib import admin

from .models import SurfRide, SurfSession, SurfSpot


@admin.register(SurfSpot)
class SurfSpotAdmin(admin.ModelAdmin):
    list_display = ["name", "country_code", "latitude", "longitude", "created_at"]
    list_filter = ["country_code", "break_type", "best_tide"]
    search_fields = ["name", "description"]
    readonly_fields = ["created_at", "updated_at"]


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


@admin.register(SurfRide)
class SurfRideAdmin(admin.ModelAdmin):
    list_display = ["surfsession", "wave_number", "distance", "max_speed", "time"]
    list_filter = ["surfsession__surfspot"]
    search_fields = ["surfsession__user__email", "surfsession__surfspot__name"]
