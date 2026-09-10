"""DB-free deployment smoke for the worker's read-only FES2022b mount."""

from __future__ import annotations

import math
from datetime import UTC, datetime

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from weather.tide import extract_constituents, predict_tide_heights


class Command(BaseCommand):
    """Validate the configured worker dataset and calculation path."""

    help = "Check FES2022b files and real tide prediction without reading or writing the database."
    requires_system_checks = []

    def handle(self, *args: object, **options: object) -> None:
        """Fail deployment if real extraction or the reference prediction fails."""
        # Fixed public Ericeira reference, not a production SurfSpot. A fixed UTC
        # day makes the short plausibility check independent of deployment time.
        try:
            constants = extract_constituents(38.9626, -9.4195, settings.TIDE_MODEL_DIR)
            predictions = predict_tide_heights(
                constants, datetime(2026, 3, 17, tzinfo=UTC), days=1
            )
            heights = [point["height"] for point in predictions]
            if (
                len(heights) < 145
                or not all(math.isfinite(h) and abs(h) <= 5.0 for h in heights)
                or not 0.5 < max(heights) - min(heights) < 6.0
            ):
                raise ValueError(
                    "reference prediction is incomplete, non-finite or implausible"
                )
        except Exception as exc:
            raise CommandError(f"FES2022b check failed: {exc}") from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"FES2022b check passed: {len(constants)} constituents, "
                f"{len(predictions)} predictions at Ericeira; "
                f"height range {min(heights):.3f} to {max(heights):.3f} m. "
                "No database access; this is a smoke check, not geophysical validation."
            )
        )
