"""Fix SurfSession timestamps that were stored with local timezone as UTC.

Bug: Garmin Connect exports naive timestamps in the activity's local timezone.
The CSV parser used timezone.make_aware(dt) which assumes UTC, so all sessions
are shifted by the spot's UTC offset.

Example: A session at 17:00 CET in Madrid is stored as 17:00 UTC instead of 16:00 UTC.

Approach: Same as fix_weather_timezone.py — group by offset, shift with SQL UPDATE.
Much fewer rows (~200 sessions vs 328K weather rows), collision risk negligible
(sessions are minutes apart, shift is 1-2h).

Usage:
    python manage.py fix_session_timezone                              # dry-run
    python manage.py fix_session_timezone --apply --spot "Salinas"     # one spot
    python manage.py fix_session_timezone --apply                      # all spots

See: docs/plans/timezone-standardization.md
"""

from collections import defaultdict
from zoneinfo import ZoneInfo

from django.core.management.base import BaseCommand
from django.db import connection, transaction
from timezonefinder import TimezoneFinder

from surf.models import SurfSession, SurfSpot

UTC = ZoneInfo("UTC")


class Command(BaseCommand):
    """Fix session timestamps stored with local timezone as UTC."""

    help = "Fix session timestamps stored with local timezone as UTC"

    def add_arguments(self, parser):
        """Add --apply and --spot arguments."""
        parser.add_argument(
            "--apply",
            action="store_true",
            help="Actually apply. Without this, dry-run only.",
        )
        parser.add_argument(
            "--spot",
            type=str,
            default=None,
            help="Only process a specific spot (name substring match).",
        )

    def handle(self, *args, **options):
        """Run the timezone fix for session timestamps."""
        apply = options["apply"]
        spot_filter = options["spot"]
        tf = TimezoneFinder()

        total_sessions = SurfSession.objects.count()
        self.stdout.write(f"Total sessions: {total_sessions:,}")

        if apply:
            self.stdout.write(self.style.WARNING("APPLYING changes"))
        else:
            self.stdout.write(
                self.style.WARNING("DRY RUN -- pass --apply to write changes")
            )
        self.stdout.write("")

        # Get spots that have sessions
        spot_ids = SurfSession.objects.values_list("surfspot_id", flat=True).distinct()
        spots = SurfSpot.objects.filter(id__in=spot_ids)
        if spot_filter:
            spots = spots.filter(name__icontains=spot_filter)

        grand_total_shifted = 0
        grand_total_collisions = 0
        grand_total_skipped = 0

        for spot in spots:
            shifted, collisions, skipped = self._process_spot(spot, tf, apply)
            grand_total_shifted += shifted
            grand_total_collisions += collisions
            grand_total_skipped += skipped

        self.stdout.write("")
        if apply:
            self.stdout.write(
                self.style.SUCCESS(
                    f"Done: {grand_total_shifted:,} sessions shifted, "
                    f"{grand_total_collisions} collisions deleted"
                )
            )
        else:
            self.stdout.write(
                f"Summary: {grand_total_skipped:,} sessions to shift, "
                f"{grand_total_collisions} collisions detected"
            )
            self.stdout.write("Run with --apply to write changes")

    def _process_spot(self, spot, tf, apply):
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

        # Load all sessions for this spot
        rows = list(
            SurfSession.objects.filter(surfspot=spot)
            .order_by("datetime")
            .values_list("id", "datetime")
        )

        if not rows:
            return 0, 0, 0

        # --- Step 1: Calculate target UTC for each session, group by offset ---
        offset_groups = defaultdict(
            list
        )  # offset_seconds -> [(id, stored_dt, target_dt)]
        target_map = defaultdict(list)  # target_dt -> [(id, offset_sec)]

        for row_id, stored_dt in rows:
            # stored_dt is labeled UTC but is actually local time
            local_dt = stored_dt.replace(tzinfo=tz)
            true_utc = local_dt.astimezone(UTC)
            offset_sec = int(
                (stored_dt - true_utc.replace(tzinfo=stored_dt.tzinfo)).total_seconds()
            )

            if offset_sec == 0:
                continue

            offset_groups[offset_sec].append((row_id, stored_dt, true_utc))
            target_map[true_utc.replace(tzinfo=stored_dt.tzinfo)].append(
                (row_id, offset_sec)
            )

        # --- Step 2: Detect collisions (extremely unlikely for sessions) ---
        collision_delete_ids = set()
        for target_dt, sources in target_map.items():
            if len(sources) > 1:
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

        # Remove collision rows from offset_groups
        for offset_sec in offset_groups:
            offset_groups[offset_sec] = [
                (rid, sdt, tdt)
                for rid, sdt, tdt in offset_groups[offset_sec]
                if rid not in collision_delete_ids
            ]

        # --- Step 3: Print summary with individual sessions ---
        total_to_shift = sum(len(g) for g in offset_groups.values())
        rows_already_utc = len(rows) - total_to_shift - len(collision_delete_ids)

        if total_to_shift == 0 and not collision_delete_ids:
            if rows_already_utc > 0:
                self.stdout.write(
                    f"  {spot.name} ({tz_name}): {rows_already_utc} sessions already UTC, nothing to shift"
                )
            return 0, 0, 0

        self.stdout.write(f"  {spot.name} ({tz_name}):")

        for offset_sec in sorted(offset_groups.keys(), reverse=True):
            group = offset_groups[offset_sec]
            if not group:
                continue
            offset_h = offset_sec / 3600
            self.stdout.write(f"    Offset {offset_h:+.0f}h: {len(group)} session(s)")
            # Show each session (few enough to list individually)
            for _, stored_dt, true_utc in group:
                self.stdout.write(
                    f"      {stored_dt.strftime('%Y-%m-%d %H:%M')} -> "
                    f"{true_utc.strftime('%Y-%m-%d %H:%M')} UTC"
                )

        if rows_already_utc > 0:
            self.stdout.write(
                f"    Offset  0h: {rows_already_utc} session(s) (already UTC)"
            )

        self.stdout.write(f"    Total: {total_to_shift} session(s) to shift")

        if not apply:
            return 0, len(collision_delete_ids), total_to_shift

        # --- Step 4: Apply shifts within a transaction ---
        count_before = SurfSession.objects.filter(surfspot=spot).count()

        with transaction.atomic():
            if collision_delete_ids:
                SurfSession.objects.filter(id__in=collision_delete_ids).delete()
                self.stdout.write(
                    f"    -> deleted {len(collision_delete_ids)} collision session(s)"
                )

            for offset_sec in sorted(offset_groups.keys(), reverse=True):
                group = offset_groups[offset_sec]
                if not group:
                    continue

                ids = [rid for rid, _, _ in group]
                offset_h = offset_sec / 3600

                with connection.cursor() as cursor:
                    cursor.execute(
                        "UPDATE surf_surfsession "
                        "SET datetime = datetime - INTERVAL '%s seconds' "
                        "WHERE id = ANY(%s)",
                        [offset_sec, ids],
                    )
                    affected = cursor.rowcount

                self.stdout.write(
                    f"    -> shifted {offset_h:+.0f}h group: {affected} session(s)"
                )

            # Verify row count
            count_after = SurfSession.objects.filter(surfspot=spot).count()
            expected = count_before - len(collision_delete_ids)

            if count_after != expected:
                raise RuntimeError(
                    f"Row count mismatch for {spot.name}! "
                    f"Before: {count_before}, expected: {expected}, "
                    f"actual: {count_after}. Rolling back."
                )

            self.stdout.write(
                self.style.SUCCESS(
                    f"    Verification: {count_before} before, {count_after} after OK"
                )
            )

        return total_to_shift, len(collision_delete_ids), 0
