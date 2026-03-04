"""Data migration: copy session_*_avg values from SurfSpot to SurfSpotSessionStats."""

from django.db import migrations


def forward(apps, schema_editor):
    SurfSpot = apps.get_model("surf", "SurfSpot")
    SurfSpotSessionStats = apps.get_model("surf", "SurfSpotSessionStats")

    for spot in SurfSpot.objects.all():
        has_data = any(
            [
                spot.session_swell_direction_min_avg,
                spot.session_swell_size_min_avg,
                spot.session_wind_direction_min_avg,
                spot.session_wind_speed_min_avg,
                spot.session_swell_wave_period_min_avg,
            ]
        )
        if has_data:
            SurfSpotSessionStats.objects.create(
                spot=spot,
                swell_direction_avg_min=spot.session_swell_direction_min_avg,
                swell_direction_avg_max=spot.session_swell_direction_max_avg,
                swell_size_avg_min=spot.session_swell_size_min_avg,
                swell_size_avg_max=spot.session_swell_size_max_avg,
                swell_wave_period_avg_min=spot.session_swell_wave_period_min_avg,
                swell_wave_period_avg_max=spot.session_swell_wave_period_max_avg,
                wind_direction_avg_min=spot.session_wind_direction_min_avg,
                wind_direction_avg_max=spot.session_wind_direction_max_avg,
                wind_speed_avg_min=spot.session_wind_speed_min_avg,
                wind_speed_avg_max=spot.session_wind_speed_max_avg,
                sessions_count=spot.sessions.count(),
            )


def backward(apps, schema_editor):
    SurfSpotSessionStats = apps.get_model("surf", "SurfSpotSessionStats")

    for stats in SurfSpotSessionStats.objects.all():
        spot = stats.spot
        spot.session_swell_direction_min_avg = stats.swell_direction_avg_min
        spot.session_swell_direction_max_avg = stats.swell_direction_avg_max
        spot.session_swell_size_min_avg = stats.swell_size_avg_min
        spot.session_swell_size_max_avg = stats.swell_size_avg_max
        spot.session_swell_wave_period_min_avg = stats.swell_wave_period_avg_min
        spot.session_swell_wave_period_max_avg = stats.swell_wave_period_avg_max
        spot.session_wind_direction_min_avg = stats.wind_direction_avg_min
        spot.session_wind_direction_max_avg = stats.wind_direction_avg_max
        spot.session_wind_speed_min_avg = stats.wind_speed_avg_min
        spot.session_wind_speed_max_avg = stats.wind_speed_avg_max
        spot.save()


class Migration(migrations.Migration):
    dependencies = [
        ("surf", "0012_add_surfspot_session_stats_remove_session_avg_fields"),
    ]

    operations = [
        migrations.RunPython(forward, backward),
    ]
