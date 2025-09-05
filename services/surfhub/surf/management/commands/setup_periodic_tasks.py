"""Management command to set up periodic tasks for surf analytics."""

from django.core.management.base import BaseCommand
from django_celery_beat.models import CrontabSchedule, IntervalSchedule, PeriodicTask


class Command(BaseCommand):
    """Django management command to set up periodic Celery tasks."""

    help = "Set up periodic tasks for surf analytics platform"

    def handle(self, *args, **options):
        """Handle the management command execution."""
        self.stdout.write("Setting up periodic tasks...")

        # Create or get schedules
        hourly_schedule, created = IntervalSchedule.objects.get_or_create(
            every=1,
            period=IntervalSchedule.HOURS,
        )
        if created:
            self.stdout.write(f"Created hourly schedule: {hourly_schedule}")

        twelve_hour_schedule, created = IntervalSchedule.objects.get_or_create(
            every=12,
            period=IntervalSchedule.HOURS,
        )
        if created:
            self.stdout.write(f"Created 12-hour schedule: {twelve_hour_schedule}")

        daily_2am_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=0,
            hour=2,
            day_of_week="*",
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created daily 2AM schedule: {daily_2am_schedule}")

        weekly_schedule, created = CrontabSchedule.objects.get_or_create(
            minute=0,
            hour=3,
            day_of_week=1,  # Monday
            day_of_month="*",
            month_of_year="*",
        )
        if created:
            self.stdout.write(f"Created weekly schedule: {weekly_schedule}")

        # Create periodic tasks
        tasks_to_create = [
            {
                "name": "Update Spot Forecasts",
                "task": "weather.tasks.update_spot_forecasts",
                "schedule": hourly_schedule,
                "description": "Update weather forecasts for all surf spots every hour",
            },
            {
                "name": "Clean Up Old Weather Data",
                "task": "weather.tasks.cleanup_old_weather_data",
                "schedule": daily_2am_schedule,
                "description": "Clean up weather data older than 30 days (runs daily at 2 AM)",
            },
            {
                "name": "Update Spot Recommendations",
                "task": "surf.tasks.update_spot_recommendations",
                "schedule": hourly_schedule,
                "description": "Update recommendation scores for all surf spots every hour",
            },
            {
                "name": "Clean Up Inactive Users",
                "task": "users.tasks.cleanup_inactive_users",
                "schedule": weekly_schedule,
                "description": "Weekly cleanup of inactive user data (runs Mondays at 3 AM)",
            },
            {
                "name": "Analyze Historical Data Gaps",
                "task": "weather.tasks.analyze_historical_data_gaps",
                "schedule": twelve_hour_schedule,
                "description": "Analyze surf sessions to identify and queue missing historical data (every 12 hours)",
            },
        ]

        for task_config in tasks_to_create:
            periodic_task, created = PeriodicTask.objects.update_or_create(
                name=task_config["name"],
                defaults={
                    "task": task_config["task"],
                    "interval": task_config["schedule"]
                    if isinstance(task_config["schedule"], IntervalSchedule)
                    else None,
                    "crontab": task_config["schedule"]
                    if isinstance(task_config["schedule"], CrontabSchedule)
                    else None,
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
