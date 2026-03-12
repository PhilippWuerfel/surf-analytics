"""Merge a source surf spot into a target surf spot.

Reassigns sessions, preferences, and optionally weather data from the source
to the target spot, then deletes the source. Designed for consolidating
private spots into their public equivalents.

Usage:
    python manage.py merge_spots 11 55                    # dry-run
    python manage.py merge_spots 11 55 --apply            # execute (delete source weather)
    python manage.py merge_spots 11 55 --apply --keep-weather  # move unique weather records
"""

import logging
from math import asin, cos, radians, sin, sqrt

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from surf.models import (
    SurfSession,
    SurfSpot,
    SurfSpotSessionStats,
    UserSurfSpotPreferences,
)
from weather.models import WeatherData

logger = logging.getLogger(__name__)

PROXIMITY_THRESHOLD_M = 250


class Command(BaseCommand):
    """Merge a source surf spot into a target surf spot."""

    help = "Merge a source surf spot into a target spot (reassign sessions, prefs, weather)"

    def add_arguments(self, parser):
        """Define source_id, target_id, --apply, and --keep-weather arguments."""
        parser.add_argument("source_id", type=int, help="ID of the spot to merge FROM")
        parser.add_argument("target_id", type=int, help="ID of the spot to merge INTO")
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Actually apply. Without this, dry-run only.",
        )
        parser.add_argument(
            "--keep-weather",
            action="store_true",
            help="Move unique weather records to target instead of deleting all.",
        )

    def handle(self, *args, **options):
        """Run the spot merge (dry-run by default)."""
        source_id = options["source_id"]
        target_id = options["target_id"]
        apply = options["apply"]
        keep_weather = options["keep_weather"]

        if source_id == target_id:
            raise CommandError("Source and target must be different spots.")

        try:
            source = SurfSpot.objects.select_related("created_by").get(id=source_id)
        except SurfSpot.DoesNotExist:
            raise CommandError(f"Source spot id={source_id} not found.") from None

        try:
            target = SurfSpot.objects.select_related("created_by").get(id=target_id)
        except SurfSpot.DoesNotExist:
            raise CommandError(f"Target spot id={target_id} not found.") from None

        # Proximity safety check
        distance = self._haversine_m(
            float(source.latitude),
            float(source.longitude),
            float(target.latitude),
            float(target.longitude),
        )
        if distance > PROXIMITY_THRESHOLD_M:
            raise CommandError(
                f"Spots are {distance:.0f}m apart (threshold: {PROXIMITY_THRESHOLD_M}m). "
                f"This doesn't look like the same location. Aborting."
            )

        source_owner = source.created_by.email if source.created_by else "none"
        target_owner = target.created_by.email if target.created_by else "none"

        mode = "APPLYING" if apply else "DRY RUN"
        self.stdout.write(self.style.WARNING(f"{mode}"))
        self.stdout.write("")

        self._print_spot("SOURCE", source)
        self._print_spot("TARGET", target)

        log_context = {
            "source_id": source_id,
            "source_name": source.name,
            "source_owner": source_owner,
            "source_visibility": source.visibility,
            "target_id": target_id,
            "target_name": target.name,
            "target_owner": target_owner,
            "target_visibility": target.visibility,
            "keep_weather": keep_weather,
        }
        logger.info("merge_spots: start (%s)", mode, extra=log_context)

        # Analyze what needs to happen
        sessions = SurfSession.objects.filter(surfspot=source)
        prefs = UserSurfSpotPreferences.objects.filter(spot=source)
        stats = SurfSpotSessionStats.objects.filter(spot=source)
        weather = WeatherData.objects.filter(surfspot=source)

        target_pref_user_ids = set(
            UserSurfSpotPreferences.objects.filter(spot=target).values_list(
                "user_id", flat=True
            )
        )
        movable_prefs = prefs.exclude(user_id__in=target_pref_user_ids)
        conflict_prefs = prefs.filter(user_id__in=target_pref_user_ids)

        self.stdout.write("=" * 60)
        self.stdout.write(f"  Sessions to reassign:      {sessions.count()}")
        self.stdout.write(f"  Preferences to move:       {movable_prefs.count()}")
        self.stdout.write(f"  Preferences to skip:       {conflict_prefs.count()}")
        self.stdout.write(f"  Session stats to delete:   {stats.count()}")

        # Weather overlap analysis
        weather_unique, weather_overlap = self._analyze_weather(source, target, weather)
        if keep_weather:
            self.stdout.write(f"  Weather unique (to move):  {weather_unique}")
            self.stdout.write(f"  Weather overlap (to drop): {weather_overlap}")
        else:
            self.stdout.write(f"  Weather to delete:         {weather.count()}")
            if weather_unique > 0:
                self.stdout.write(
                    self.style.WARNING(
                        f"  ({weather_unique} unique records will be lost — use --keep-weather to preserve)"
                    )
                )

        if not apply:
            self.stdout.write("")
            self.stdout.write("Run with --apply to execute.")
            return

        # Execute merge
        self.stdout.write("")
        with transaction.atomic():
            n_sessions = sessions.update(surfspot=target)
            self.stdout.write(f"  Reassigned {n_sessions} sessions")

            n_prefs_moved = movable_prefs.update(spot=target)
            n_prefs_deleted = conflict_prefs.delete()[0]
            self.stdout.write(
                f"  Moved {n_prefs_moved} preferences, deleted {n_prefs_deleted} conflicts"
            )

            n_stats = stats.delete()[0]
            self.stdout.write(f"  Deleted {n_stats} session stats")

            if keep_weather:
                n_moved, n_dropped = self._merge_weather(source, target, weather)
                self.stdout.write(
                    f"  Moved {n_moved} unique weather records, dropped {n_dropped} duplicates"
                )
            else:
                n_weather = weather.delete()[0]
                n_moved, n_dropped = 0, 0
                self.stdout.write(f"  Deleted {n_weather} weather records")

            source.delete()
            self.stdout.write(f"  Deleted source spot: {source.name} (id={source_id})")

        logger.info(
            "merge_spots: complete — '%s' (id=%d, owner=%s) merged into '%s' (id=%d, owner=%s) | "
            "sessions=%d, prefs_moved=%d, prefs_deleted=%d, stats_deleted=%d, "
            "weather_moved=%d, weather_dropped=%d",
            source.name,
            source_id,
            source_owner,
            target.name,
            target_id,
            target_owner,
            n_sessions,
            n_prefs_moved,
            n_prefs_deleted,
            n_stats,
            n_moved if keep_weather else 0,
            n_dropped if keep_weather else n_weather,
        )

        self.stdout.write("")
        self.stdout.write(self.style.SUCCESS("Merge complete."))

    def _print_spot(self, label, spot):
        owner = spot.created_by.email if spot.created_by else "none"
        sessions = SurfSession.objects.filter(surfspot=spot).count()
        weather = WeatherData.objects.filter(surfspot=spot).count()
        self.stdout.write(f"  {label}: {spot.name} (id={spot.id})")
        self.stdout.write(f"    Visibility: {spot.visibility}, Owner: {owner}")
        self.stdout.write(f"    Sessions: {sessions}, Weather records: {weather}")
        self.stdout.write("")

    @staticmethod
    def _haversine_m(lat1, lon1, lat2, lon2):
        """Haversine distance in meters between two lat/lon points."""
        r = 6_371_000
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        a = sin(dlat / 2) ** 2 + cos(lat1) * cos(lat2) * sin(dlon / 2) ** 2
        return 2 * r * asin(sqrt(a))

    def _analyze_weather(self, source, target, source_weather):
        """Return (unique_to_source, overlap) counts based on (datetime, source_id) keys."""
        target_keys = set(
            WeatherData.objects.filter(surfspot=target).values_list(
                "datetime", "source_id"
            )
        )
        source_keys = set(source_weather.values_list("datetime", "source_id"))
        overlap = len(source_keys & target_keys)
        unique = len(source_keys - target_keys)
        return unique, overlap

    def _merge_weather(self, source, target, source_weather):
        """Move unique weather records to target, delete duplicates."""
        target_keys = set(
            WeatherData.objects.filter(surfspot=target).values_list(
                "datetime", "source_id"
            )
        )

        move_ids = []
        drop_ids = []
        for wd_id, dt, src_id in source_weather.values_list(
            "id", "datetime", "source_id"
        ):
            if (dt, src_id) in target_keys:
                drop_ids.append(wd_id)
            else:
                move_ids.append(wd_id)

        if move_ids:
            WeatherData.objects.filter(id__in=move_ids).update(surfspot=target)
        if drop_ids:
            WeatherData.objects.filter(id__in=drop_ids).delete()

        return len(move_ids), len(drop_ids)
