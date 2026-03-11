"""Remove legacy best_* fields from SurfSpot, make lat/lon mandatory,
make SurfSpotSessionStats.user non-nullable."""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("surf", "0020_migrate_best_fields_and_stats_user"),
    ]

    operations = [
        # Remove legacy best_* fields from SurfSpot
        migrations.RemoveField(model_name="surfspot", name="best_sea_level_any"),
        migrations.RemoveField(model_name="surfspot", name="best_sea_level_max"),
        migrations.RemoveField(model_name="surfspot", name="best_sea_level_min"),
        migrations.RemoveField(model_name="surfspot", name="best_swell_direction_max"),
        migrations.RemoveField(model_name="surfspot", name="best_swell_direction_min"),
        migrations.RemoveField(model_name="surfspot", name="best_swell_size_max"),
        migrations.RemoveField(model_name="surfspot", name="best_swell_size_min"),
        migrations.RemoveField(
            model_name="surfspot", name="best_swell_wave_period_max"
        ),
        migrations.RemoveField(
            model_name="surfspot", name="best_swell_wave_period_min"
        ),
        migrations.RemoveField(model_name="surfspot", name="best_tide"),
        migrations.RemoveField(model_name="surfspot", name="best_wind_direction_max"),
        migrations.RemoveField(model_name="surfspot", name="best_wind_direction_min"),
        migrations.RemoveField(model_name="surfspot", name="best_wind_speed_max"),
        migrations.RemoveField(model_name="surfspot", name="best_wind_speed_min"),
        # Make lat/lon mandatory (spots without coords should not exist after data cleanup)
        migrations.AlterField(
            model_name="surfspot",
            name="latitude",
            field=models.DecimalField(decimal_places=6, max_digits=9),
        ),
        migrations.AlterField(
            model_name="surfspot",
            name="longitude",
            field=models.DecimalField(decimal_places=6, max_digits=9),
        ),
        # Make SurfSpotSessionStats.user non-nullable
        migrations.AlterField(
            model_name="surfspotsessionstats",
            name="user",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="spot_session_stats",
                to=settings.AUTH_USER_MODEL,
            ),
        ),
    ]
