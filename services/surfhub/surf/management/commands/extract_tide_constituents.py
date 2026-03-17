from django.core.management.base import BaseCommand

from surf.models import SurfSpot
from weather.tasks import TIDE_EXTRACTION_DELAY_SECONDS, extract_tide_for_spot


class Command(BaseCommand):
    """Dispatch tide constituent extraction tasks for surf spots."""

    help = "Dispatch tide constituent extraction tasks for surf spots"

    def add_arguments(self, parser):
        """Add command arguments."""
        parser.add_argument(
            "--all",
            action="store_true",
            help="Force re-extract for all spots (default: only spots missing constituents)",
        )
        parser.add_argument(
            "--spot-id",
            type=int,
            help="Extract for a single spot by ID",
        )

    def handle(self, *args, **options):
        """Dispatch staggered extraction tasks via Celery."""
        if options["spot_id"]:
            try:
                spot = SurfSpot.objects.get(id=options["spot_id"])
            except SurfSpot.DoesNotExist:
                self.stderr.write(f"Spot {options['spot_id']} not found")
                return
            extract_tide_for_spot.delay(spot.id)
            self.stdout.write(f"Dispatched extraction for {spot.name} (id={spot.id})")
            return

        spots = SurfSpot.objects.all()
        if not options["all"]:
            spots = spots.filter(tide_constants__isnull=True)

        spot_ids = list(spots.values_list("id", flat=True))
        if not spot_ids:
            self.stdout.write("All spots already have tide constituents")
            return

        for i, spot_id in enumerate(spot_ids):
            extract_tide_for_spot.apply_async(
                args=[spot_id],
                countdown=i * TIDE_EXTRACTION_DELAY_SECONDS,
            )

        total_time = len(spot_ids) * TIDE_EXTRACTION_DELAY_SECONDS
        self.stdout.write(
            f"Dispatched {len(spot_ids)} extraction tasks "
            f"(staggered ~{total_time}s total)"
        )
