"""Remove session_*_avg fields from SurfSpot after data migration to SurfSpotSessionStats."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("surf", "0013_migrate_session_metrics_to_stats"),
    ]

    operations = [
        migrations.RemoveField(
            model_name="surfspot",
            name="session_swell_direction_max_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_swell_direction_min_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_swell_size_max_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_swell_size_min_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_swell_wave_period_max_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_swell_wave_period_min_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_wind_direction_max_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_wind_direction_min_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_wind_speed_max_avg",
        ),
        migrations.RemoveField(
            model_name="surfspot",
            name="session_wind_speed_min_avg",
        ),
    ]
