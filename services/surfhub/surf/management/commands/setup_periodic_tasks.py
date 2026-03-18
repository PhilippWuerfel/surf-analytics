"""Management command to set up periodic tasks for surf analytics."""

from django.core.management.base import BaseCommand
from django_celery_beat.models import CrontabSchedule, PeriodicTask


class Command(BaseCommand):
    """Django management command to set up periodic Celery tasks."""

    help = "Set up periodic tasks for surf analytics platform"

    def handle(self, *args, **options):
        """Handle the management command execution."""
        self.stdout.write("Setting up periodic tasks...")

        # Create or get schedules
        # Every 3h, offset 15min after Open-Meteo model runs (00, 06, 12, 18 UTC)
        forecast_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=15,
            hour="0,3,6,9,12,15,18,21",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created forecast schedule: {forecast_schedule}")

        # Session stats: 0:30 and 12:30 UTC
        stats_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=30,
            hour="0,12",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created stats schedule: {stats_schedule}")

        # Historical gaps: 0:45 and 12:45 UTC (after stats)
        gaps_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=45,
            hour="0,12",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created gaps schedule: {gaps_schedule}")

        # Auto-derive preferences: daily 1:00 UTC
        prefs_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=0,
            hour="1",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created prefs schedule: {prefs_schedule}")

        # Auto-derive weights: daily 1:15 UTC
        weights_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=15,
            hour="1",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created weights schedule: {weights_schedule}")

        # Create periodic tasks
        # Tide predictions: daily 2:00 UTC
        tide_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=0,
            hour="2",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created tide schedule: {tide_schedule}")

        # Tide backfill: daily 2:15 UTC (after forward predictions, before cleanup)
        tide_backfill_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=15,
            hour="2",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(
                f"Created tide backfill schedule: {tide_backfill_schedule}"
            )

        # Tide cleanup: daily 2:30 UTC
        tide_cleanup_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=30,
            hour="2",
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created tide cleanup schedule: {tide_cleanup_schedule}")

        tasks_to_create = [
            {
                "name": "Update Spot Forecasts",
                "task": "weather.tasks.update_spot_forecasts",
                "schedule": forecast_schedule,
                "description": "Update weather forecasts for all surf spots every 3h (aligned to Open-Meteo model runs)",
            },
            {
                "name": "Update Spot Session Stats",
                "task": "surf.tasks.update_spot_session_stats",
                "schedule": stats_schedule,
                "description": "Recalculate session condition stats for all spots (0:30, 12:30 UTC)",
            },
            {
                "name": "Analyze Historical Data Gaps",
                "task": "weather.tasks.analyze_historical_data_gaps",
                "schedule": gaps_schedule,
                "description": "Identify and queue missing historical weather data (0:45, 12:45 UTC)",
            },
            {
                "name": "Derive Spot Preferences",
                "task": "surf.tasks.derive_all_preferences",
                "schedule": prefs_schedule,
                "description": "Re-derive P25-P75 preference ranges for opted-in spots (daily 1:00 UTC)",
            },
            {
                "name": "Derive Dimension Weights",
                "task": "surf.tasks.derive_all_weights",
                "schedule": weights_schedule,
                "description": "Update scoring weights for opted-in spots (daily 1:15 UTC)",
            },
            {
                "name": "Update Tide Predictions",
                "task": "weather.tasks.update_tide_predictions",
                "schedule": tide_schedule,
                "description": "Predict 8-day tide heights for all spots with constituents (daily 2:00 UTC)",
            },
            {
                "name": "Backfill Tide Predictions",
                "task": "weather.tasks.backfill_tide_predictions",
                "schedule": tide_backfill_schedule,
                "description": "Compute historical tide data for session/check dates (daily 2:15 UTC)",
            },
            {
                "name": "Cleanup Old Tide Predictions",
                "task": "weather.tasks.cleanup_old_tide_predictions",
                "schedule": tide_cleanup_schedule,
                "description": "Delete tide predictions older than 2 days (daily 2:30 UTC)",
            },
        ]

        for task_config in tasks_to_create:
            periodic_task, created = PeriodicTask.objects.update_or_create(
                name=task_config["name"],
                defaults={
                    "task": task_config["task"],
                    "interval": None,
                    "crontab": task_config["schedule"],
                    "enabled": True,
                    "description": task_config["description"],
                },
            )

            if created:
                self.stdout.write(
                    self.style.SUCCESS(f"Created periodic task: {task_config['name']}")
                )
            else:
                self.stdout.write(
                    self.style.WARNING(f"Updated existing task: {task_config['name']}")
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Successfully set up {len(tasks_to_create)} periodic tasks!"
            )
        )

        # Display summary
        self.stdout.write("\n" + "=" * 50)
        self.stdout.write("PERIODIC TASKS SUMMARY:")
        self.stdout.write("=" * 50)

        all_tasks = PeriodicTask.objects.filter(enabled=True)
        for task in all_tasks:
            schedule_info = ""
            if task.interval:
                schedule_info = f"Every {task.interval.every} {task.interval.period}"
            elif task.crontab:
                cron = task.crontab
                schedule_info = f"Cron: {cron.minute} {cron.hour} {cron.day_of_month} {cron.month_of_year} {cron.day_of_week}"

            self.stdout.write(f"• {task.name}: {schedule_info}")
            self.stdout.write(f"  Task: {task.task}")
            self.stdout.write(
                f"  Status: {'✅ Enabled' if task.enabled else '❌ Disabled'}"
            )
            self.stdout.write("")

        self.stdout.write("You can manage these tasks through:")
        self.stdout.write("1. Django Admin: /admin/django_celery_beat/periodictask/")
        self.stdout.write("2. Flower UI: http://localhost:5555")
        self.stdout.write("3. This management command")
