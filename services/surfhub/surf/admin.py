from django.contrib import admin

from .models import (
    SurfSession,
    SurfSpot,
    SurfSpotCheck,
    SurfSpotSessionStats,
    UserSurfSpotPreferences,
)


@admin.register(SurfSpot)
class SurfSpotAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "country",
        "latitude",
        "longitude",
        "visibility",
        "last_forecast_update",
        "created_at",
    ]
    list_filter = ["visibility", "created_by", "break_type", "country"]
    search_fields = ["name", "description"]
    readonly_fields = ["created_at", "updated_at"]
    actions = ["make_public", "make_private"]

    @admin.action(description="Mark selected spots as public")
    def make_public(self, request, queryset):
        updated = queryset.update(visibility="public")
        self.message_user(request, f"{updated} spot(s) marked as public.")

    @admin.action(description="Mark selected spots as private")
    def make_private(self, request, queryset):
        updated = queryset.update(visibility="private")
        self.message_user(request, f"{updated} spot(s) marked as private.")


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
        "user",
        "surfspot",
        "crowd_rating",
        "surf_condition_rating",
        "personal_rating",
        "datetime",
    ]
    search_fields = ["user__email", "surfspot__name", "comment"]
    readonly_fields = ["created_at", "updated_at"]
    date_hierarchy = "datetime"


@admin.register(SurfSpotCheck)
class SurfSpotCheckAdmin(admin.ModelAdmin):
    list_display = [
        "user",
        "surfspot",
        "datetime",
        "crowd_rating",
        "surf_condition_rating",
        "wave_size",
    ]
    list_filter = ["user", "surfspot", "datetime"]
    search_fields = ["user__email", "surfspot__name", "comment"]
    readonly_fields = ["created_at", "updated_at"]
    date_hierarchy = "datetime"


@admin.register(SurfSpotSessionStats)
class SurfSpotSessionStatsAdmin(admin.ModelAdmin):
    list_display = ["spot", "user", "sessions_count", "last_updated"]
    readonly_fields = ["last_updated"]


@admin.register(UserSurfSpotPreferences)
class UserSurfSpotPreferencesAdmin(admin.ModelAdmin):
    list_display = ["user", "spot"]
    list_filter = ["spot"]
    search_fields = ["user__email", "spot__name"]
