"""Data migration: copy best_* from SurfSpot to UserSurfSpotPreferences,
assign user to SurfSpotSessionStats from spot.created_by."""

from django.db import migrations

_BEST_FIELDS = [
    "best_sea_level_min",
    "best_sea_level_max",
    "best_sea_level_any",
    "best_tide",
    "best_swell_direction_min",
    "best_swell_direction_max",
    "best_swell_size_min",
    "best_swell_size_max",
    "best_swell_wave_period_min",
    "best_swell_wave_period_max",
    "best_wind_direction_min",
    "best_wind_direction_max",
    "best_wind_speed_min",
    "best_wind_speed_max",
]


def migrate_best_fields(apps, schema_editor):
    """Copy best_* values from SurfSpot to UserSurfSpotPreferences for the creator."""
    SurfSpot = apps.get_model("surf", "SurfSpot")
    UserSurfSpotPreferences = apps.get_model("surf", "UserSurfSpotPreferences")

    for spot in SurfSpot.objects.filter(created_by__isnull=False):
        has_any_pref = any(
            getattr(spot, f) not in (None, False, "") for f in _BEST_FIELDS
        )
        if not has_any_pref:
            continue

        defaults = {f: getattr(spot, f) for f in _BEST_FIELDS}
        UserSurfSpotPreferences.objects.update_or_create(
            user=spot.created_by,
            spot=spot,
            defaults=defaults,
        )


def migrate_stats_user(apps, schema_editor):
    """Assign user to SurfSpotSessionStats from spot.created_by."""
    SurfSpotSessionStats = apps.get_model("surf", "SurfSpotSessionStats")

    for stat in SurfSpotSessionStats.objects.filter(user__isnull=True):
        if stat.spot.created_by:
            stat.user = stat.spot.created_by
            stat.save(update_fields=["user"])
        else:
            # Stats without an assignable user are deleted
            stat.delete()


class Migration(migrations.Migration):
    dependencies = [
        ("surf", "0019_add_visibility_preferences_per_user_stats"),
    ]

    operations = [
        migrations.RunPython(migrate_best_fields, migrations.RunPython.noop),
        migrations.RunPython(migrate_stats_user, migrations.RunPython.noop),
    ]
