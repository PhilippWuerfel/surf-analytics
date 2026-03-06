"""Fix OpenMeteo weather data timestamps that were stored with timezone offset.

Bug: OpenMeteo API was called with timezone="auto", returning timestamps in the
spot's local timezone (e.g. 14:00 Madrid time). The parsing code treated these
naive timestamps as UTC, so all OpenMeteo data is shifted by the spot's UTC offset.

This command shifts stored timestamps back to true UTC using timezonefinder to
derive each spot's timezone from its coordinates.

Approach: group rows by their UTC offset (determined via zoneinfo), then shift
each group with a single SQL UPDATE. Within a group, all rows shift by the same
amount, so relative spacing is preserved and no collisions occur.

At DST boundaries, rows have different offsets. We process the largest offset first
so those rows move furthest "out of the way" before smaller-offset rows shift into
the freed space.

Usage:
    python manage.py fix_weather_timezone                              # dry-run
    python manage.py fix_weather_timezone --apply --spot "Salinas"     # one spot
    python manage.py fix_weather_timezone --apply                      # all spots

See: docs/plans/fix-weather-timezone-migration-v2.md
"""

from collections import defaultdict
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand
from django.db import connection, transaction
from timezonefinder import TimezoneFinder

from surf.models import SurfSpot
from weather.models import Source, WeatherData

UTC = ZoneInfo("UTC")


class Command(BaseCommand):
    """Shift OpenMeteo weather timestamps from local-stored-as-UTC to true UTC."""

    help = "Fix OpenMeteo weather timestamps stored with local timezone offset"

    def add_arguments(self, parser):
        """Add CLI flags."""
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Actually apply the fix. Without this flag, only a dry-run summary is shown.",
        )
        parser.add_argument(
            "--spot",
            type=str,
            default=None,
            help="Only process a specific spot (name substring match).",
        )

    def handle(self, *args, **options):
        """Run the timezone fix."""
        apply = options["apply"]
        spot_filter = options["spot"]
        tf = TimezoneFinder()

        om_source = Source.objects.filter(name="open-meteo").first()
        if not om_source:
            self.stdout.write("No open-meteo source found. Nothing to fix.")
            return

        total_rows = WeatherData.objects.filter(source=om_source).count()
        self.stdout.write(f"Total OpenMeteo rows: {total_rows:,}")

        if apply:
            self.stdout.write(self.style.WARNING("APPLYING changes"))
        else:
            self.stdout.write(
                self.style.WARNING("DRY RUN -- pass --apply to write changes")
            )
        self.stdout.write("")

        # Get spots that have OpenMeteo data
        spot_ids = (
            WeatherData.objects.filter(source=om_source)
            .values_list("surfspot_id", flat=True)
            .distinct()
        )
        spots = SurfSpot.objects.filter(id__in=spot_ids)
        if spot_filter:
            spots = spots.filter(name__icontains=spot_filter)

        grand_total_shifted = 0
        grand_total_collisions = 0
        grand_total_skipped = 0

        for spot in spots:
            shifted, collisions, skipped = self._process_spot(
                spot, om_source, tf, apply
            )
            grand_total_shifted += shifted
            grand_total_collisions += collisions
            grand_total_skipped += skipped

        self.stdout.write("")
        if apply:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Done: {grand_total_shifted:,} rows shifted, "
                    f"{grand_total_collisions} collisions deleted"
                )
            )
        else:
            self.stdout.write(
                f"Summary: {grand_total_skipped:,} rows to shift, "
                f"{grand_total_collisions} collisions detected"
            )
            self.stdout.write("Run with --apply to write changes")

    def _process_spot(self, spot, om_source, tf, apply):
        """Analyze and optionally fix one spot. Returns (shifted, collisions, skipped)."""
        tz_name = tf.timezone_at(lat=float(spot.latitude), lng=float(spot.longitude))
        if not tz_name:
            self.stdout.write(
                self.style.ERROR(
                    f"  {spot.name}: could not determine timezone, skipping"
                )
            )
            return 0, 0, 0

        tz = ZoneInfo(tz_name)

        # Load all row IDs and timestamps for this spot+source
        rows = list(
            WeatherData.objects.filter(surfspot=spot, source=om_source)
            .order_by("datetime")
            .values_list("id", "datetime")
        )

        if not rows:
            return 0, 0, 0

        # --- Step 1: Calculate target UTC for each row, group by offset ---
        offset_groups = defaultdict(
            list
        )  # offset_seconds -> [(row_id, stored_dt, target_dt)]
        target_map = defaultdict(
            list
        )  # target_dt -> [(row_id, offset_sec)] for collision check

        for row_id, stored_dt in rows:
            # stored_dt is labeled UTC but is actually local time.
            # Interpret it as local, then convert to true UTC.
            local_dt = stored_dt.replace(tzinfo=tz)
            true_utc = local_dt.astimezone(UTC)
            # Offset = how much the stored value is ahead of true UTC
            offset_sec = int(
                (stored_dt - true_utc.replace(tzinfo=stored_dt.tzinfo)).total_seconds()
            )

            if offset_sec == 0:
                # Already correct (e.g. Portugal in winter = UTC+0)
                continue

            offset_groups[offset_sec].append((row_id, stored_dt, true_utc))
            target_map[true_utc.replace(tzinfo=stored_dt.tzinfo)].append(
                (row_id, offset_sec)
            )

        # --- Step 2: Detect collisions (2+ rows mapping to same target) ---
        collision_delete_ids = set()
        for target_dt, sources in target_map.items():
            if len(sources) > 1:
                # Keep the row with the larger offset (further shift = more likely
                # the "real" data point), delete the other
                sources_sorted = sorted(sources, key=lambda x: x[1], reverse=True)
                keep_id, keep_offset = sources_sorted[0]
                for delete_id, delete_offset in sources_sorted[1:]:
                    collision_delete_ids.add(delete_id)
                    self.stdout.write(
                        self.style.WARNING(
                            f"    Collision at {target_dt}: "
                            f"keeping id={keep_id} (offset {keep_offset}s), "
                            f"deleting id={delete_id} (offset {delete_offset}s)"
                        )
                    )

        # Remove collision rows from offset_groups so they don't get shifted
        for offset_sec in offset_groups:
            offset_groups[offset_sec] = [
                (rid, sdt, tdt)
                for rid, sdt, tdt in offset_groups[offset_sec]
                if rid not in collision_delete_ids
            ]

        # --- Step 3: Print summary ---
        total_to_shift = sum(len(g) for g in offset_groups.values())
        rows_already_utc = len(rows) - total_to_shift - len(collision_delete_ids)

        self.stdout.write(f"  {spot.name} ({tz_name}):")

        for offset_sec in sorted(offset_groups.keys(), reverse=True):
            group = offset_groups[offset_sec]
            if not group:
                continue
            offset_h = offset_sec / 3600
            timestamps = [sdt for _, sdt, _ in group]
            date_min = min(timestamps).strftime("%Y-%m-%d")
            date_max = max(timestamps).strftime("%Y-%m-%d")
            self.stdout.write(
                f"    Offset {offset_h:+.0f}h: {len(group):,} rows ({date_min} to {date_max})"
            )

        if rows_already_utc > 0:
            self.stdout.write(
                f"    Offset  0h: {rows_already_utc:,} rows (skip, already UTC)"
            )

        if collision_delete_ids:
            self.stdout.write(f"    Collisions: {len(collision_delete_ids)}")

        self.stdout.write(f"    Total: {total_to_shift:,} rows to shift")

        if not apply:
            return 0, len(collision_delete_ids), total_to_shift

        # --- Step 4: Apply shifts within a transaction ---
        count_before = WeatherData.objects.filter(
            surfspot=spot, source=om_source
        ).count()

        with transaction.atomic():
            # Delete collision rows first
            if collision_delete_ids:
                WeatherData.objects.filter(id__in=collision_delete_ids).delete()
                self.stdout.write(
                    f"    -> deleted {len(collision_delete_ids)} collision row(s)"
                )

            # Shift each offset group (largest offset first)
            for offset_sec in sorted(offset_groups.keys(), reverse=True):
                group = offset_groups[offset_sec]
                if not group:
                    continue

                ids = [rid for rid, _, _ in group]
                offset_h = offset_sec / 3600

                # Single SQL UPDATE: shift all rows in this group atomically
                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE weather_weatherdata "
                        "SET datetime = datetime - INTERVAL '%s seconds' "
                        "WHERE id = ANY(%s)",
                        [offset_sec, ids],
                    )
                    affected = cursor.rowcount

                self.stdout.write(
                    f"    -> shifted {offset_h:+.0f}h group: {affected} rows"
                )

            # Verify row count
            count_after = WeatherData.objects.filter(
                surfspot=spot, source=om_source
            ).count()
            expected = count_before - len(collision_delete_ids)

            if count_after != expected:
                raise RuntimeError(
                    f"Row count mismatch for {spot.name}! "
                    f"Before: {count_before}, expected after: {expected}, "
                    f"actual: {count_after}. Rolling back."
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"    Verification: {count_before} before, {count_after} after "
                    + (
                        "(unchanged)"
                        if count_before == count_after
                        else f"(-{len(collision_delete_ids)} collisions)"
                    )
                )
            )

        return total_to_shift, len(collision_delete_ids), 0
