"""Tests for session overlap detection and auto-merge."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from surf.models import SurfSession, SurfSpot
from surf.services.merge import (
    find_overlapping_session,
    has_tracking_data,
)

User = get_user_model()

# Shared CSV row used across CSV import tests
_CSV_ROW = '''Activity Type,Date,Favorite,Title,Distance,Calories,session_time_surf,Avg HR,Max HR,Aerobic TE,Avg Speed,Max Speed,Training Stress Score®,Body Battery Drain,Decompression,Best Lap Time,Number of Laps,Total Waves,Longest Wave,Max Speed,Surf Time,Total Surf Distance,Avg Surf Speed,Moving Time,Elapsed Time
Surfing,2025-10-11 17:26:25,true,"Surfing Guethary","6,70","715","1:35","117","171","2,3","4,2","23,1","0,0","-6","No","01:34:42","1","20","205","23,1","15:33","2,47","11,0","01:05:02","01:34:42"'''


@pytest.fixture
def user():
    return User.objects.create_user(email="merge@example.com", password="testpass123")


@pytest.fixture
def spot(user):
    return SurfSpot.objects.create(
        name="Merge Spot",
        country="PT",
        latitude=39.0,
        longitude=-9.0,
        created_by=user,
    )


def _make_session(user, spot, dt_offset_hours=0, **kwargs):
    """Create a session at a given hour offset from a base time.

    Automatically sets has_tracking_import=True when distance is provided
    (simulating a CSV import), unless explicitly overridden.
    """
    if "has_tracking_import" not in kwargs and kwargs.get("distance") is not None:
        kwargs["has_tracking_import"] = True
    base = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
    dt = base + timedelta(hours=dt_offset_hours)
    return SurfSession.objects.create(user=user, surfspot=spot, datetime=dt, **kwargs)


# --- has_tracking_data ---


@pytest.mark.django_db
class TestHasTrackingData:
    def test_session_with_flag(self, user, spot):
        s = _make_session(user, spot, has_tracking_import=True)
        assert has_tracking_data(s) is True

    def test_session_without_flag(self, user, spot):
        s = _make_session(user, spot, personal_rating=4)
        assert has_tracking_data(s) is False

    def test_manual_session_with_elapsed_time_is_not_tracked(self, user, spot):
        """Manual session with duration entered by user is NOT tracked."""
        s = _make_session(user, spot, elapsed_time=timedelta(hours=1, minutes=30))
        assert has_tracking_data(s) is False


# --- find_overlapping_session ---


@pytest.mark.django_db
class TestFindOverlappingSession:
    def test_manual_within_tracked_range(self, user, spot):
        """Manual session at 14:00, tracked session [13:50, 15:50] → overlap found."""
        tracked = _make_session(
            user,
            spot,
            dt_offset_hours=1.83,  # ~13:50
            elapsed_time=timedelta(hours=2),
            distance=6.7,
        )
        # Query from the perspective of the manual session at 14:00
        overlap = find_overlapping_session(
            user,
            spot,
            start_dt=tracked.datetime + timedelta(minutes=10),  # 14:00
        )
        assert overlap == tracked

    def test_tracked_within_manual_range(self, user, spot):
        """Manual session with duration [14:00, 16:00], tracked at 14:32 → overlap."""
        manual = _make_session(
            user,
            spot,
            dt_offset_hours=2,  # 14:00
            elapsed_time=timedelta(hours=2),
        )
        # Query from the perspective of tracked session at 14:32
        overlap = find_overlapping_session(
            user,
            spot,
            start_dt=manual.datetime + timedelta(minutes=32),  # 14:32
        )
        assert overlap == manual

    def test_no_overlap_different_day(self, user, spot):
        """Sessions on different days → no overlap."""
        _make_session(
            user,
            spot,
            dt_offset_hours=0,
            elapsed_time=timedelta(hours=2),
        )
        overlap = find_overlapping_session(
            user,
            spot,
            start_dt=timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
            + timedelta(days=1),
        )
        assert overlap is None

    def test_no_overlap_outside_range(self, user, spot):
        """Session outside the time range → no overlap."""
        _make_session(
            user,
            spot,
            dt_offset_hours=0,  # 12:00
            elapsed_time=timedelta(hours=1),  # ends 13:00
        )
        # Query at 10:00 — before range
        base = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        overlap = find_overlapping_session(
            user,
            spot,
            start_dt=base - timedelta(hours=2),
        )
        assert overlap is None

    def test_excludes_self(self, user, spot):
        """Session doesn't match itself when exclude_id is set."""
        s = _make_session(
            user,
            spot,
            dt_offset_hours=0,
            elapsed_time=timedelta(hours=2),
        )
        overlap = find_overlapping_session(
            user,
            spot,
            start_dt=s.datetime,
            duration=s.elapsed_time,
            exclude_id=s.id,
        )
        assert overlap is None

    def test_overlap_with_duration_both_ways(self, user, spot):
        """Both sessions have duration and their ranges overlap."""
        existing = _make_session(
            user,
            spot,
            dt_offset_hours=0,  # 12:00
            elapsed_time=timedelta(hours=2),  # ends 14:00
        )
        # Query with range 13:00-15:00 (overlaps 12:00-14:00)
        base = timezone.now().replace(hour=12, minute=0, second=0, microsecond=0)
        overlap = find_overlapping_session(
            user,
            spot,
            start_dt=base + timedelta(hours=1),  # 13:00
            duration=timedelta(hours=2),  # ends 15:00
        )
        assert overlap == existing


# --- CSV import integration ---


@pytest.fixture
def utc_spot(user):
    """Spot at UTC timezone (Iceland) so CSV local times match UTC."""
    return SurfSpot.objects.create(
        name="UTC Spot",
        country="IS",
        latitude=64.1,
        longitude=-21.9,
        created_by=user,
    )


def _import_csv(user, spot, update_mode=False, csv_content=None):
    """Helper to run CSV import with shared test data."""
    from surf.services.garmin import process_garmin_csv_upload_for_spot

    return process_garmin_csv_upload_for_spot(
        user, csv_content or _CSV_ROW, spot, update_mode=update_mode
    )


# CSV datetime: 2025-10-11 17:26:25 UTC
# CSV elapsed_time: 01:34:42 → ends ~19:01:07 UTC
_CSV_DT = datetime(2025, 10, 11, 17, 26, 25, tzinfo=UTC)


@pytest.mark.django_db
class TestCSVImportAutoMerge:
    """CSV upload auto-merge: merge always happens for manual sessions."""

    # --- No match → create ---

    def test_csv_creates_new_session(self, user, utc_spot):
        """No existing session → creates new."""
        results = _import_csv(user, utc_spot, update_mode=False)
        assert results["sessions_created"] == 1

    def test_csv_creates_new_session_update_mode(self, user, utc_spot):
        """No existing session with update_mode → creates new."""
        results = _import_csv(user, utc_spot, update_mode=True)
        assert results["sessions_created"] == 1

    # --- Near-dup with tracking → re-import (checkbox-gated) ---

    def test_csv_skips_near_dup_with_tracking(self, user, utc_spot):
        """Near-duplicate with tracking data, no update_mode → skip."""
        SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=_CSV_DT,
            distance=5.0,
            elapsed_time=timedelta(hours=1),
            has_tracking_import=True,
        )
        results = _import_csv(user, utc_spot, update_mode=False)
        assert results["sessions_skipped"] == 1
        assert results["sessions_merged"] == 0

    def test_csv_updates_near_dup_with_tracking(self, user, utc_spot):
        """Near-duplicate with tracking data, update_mode → update."""
        SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=_CSV_DT,
            distance=5.0,
            elapsed_time=timedelta(hours=1),
            has_tracking_import=True,
        )
        results = _import_csv(user, utc_spot, update_mode=True)
        assert results["sessions_updated"] == 1
        assert results["sessions_merged"] == 0

    # --- Near-dup without tracking → auto-merge (always) ---

    def test_csv_auto_merges_near_dup_without_tracking(self, user, utc_spot):
        """Near-duplicate without tracking, no update_mode → auto-merge."""
        manual = SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=_CSV_DT + timedelta(minutes=2),  # within ±5 min
            personal_rating=4,
            wave_size="chest-head",
        )
        results = _import_csv(user, utc_spot, update_mode=False)

        assert results["sessions_merged"] == 1
        assert results["sessions_created"] == 0
        manual.refresh_from_db()
        assert manual.total_waves == 20
        assert manual.distance == 6.7
        assert manual.personal_rating == 4  # preserved

    def test_csv_auto_merges_near_dup_without_tracking_update_mode(
        self, user, utc_spot
    ):
        """Near-duplicate without tracking, update_mode → auto-merge."""
        manual = SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=_CSV_DT + timedelta(minutes=2),
            personal_rating=3,
        )
        results = _import_csv(user, utc_spot, update_mode=True)

        assert results["sessions_merged"] == 1
        manual.refresh_from_db()
        assert manual.total_waves == 20
        assert manual.personal_rating == 3  # preserved

    # --- Overlap without tracking → auto-merge (always) ---

    def test_csv_auto_merges_overlap_without_tracking(self, user, utc_spot):
        """Manual session within CSV time range, no update_mode → auto-merge."""
        manual = SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=datetime(2025, 10, 11, 18, 0, 0, tzinfo=UTC),  # within range
            personal_rating=4,
            surf_condition_rating=5,
            wave_size="chest-head",
            comment="Great waves!",
        )
        results = _import_csv(user, utc_spot, update_mode=False)

        assert results["sessions_merged"] == 1
        assert results["sessions_created"] == 0
        manual.refresh_from_db()
        assert manual.total_waves == 20
        assert manual.distance == 6.7
        assert manual.personal_rating == 4
        assert manual.comment == "Great waves!"

    def test_csv_auto_merges_overlap_without_tracking_update_mode(self, user, utc_spot):
        """Manual session within CSV time range, update_mode → auto-merge."""
        manual = SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=datetime(2025, 10, 11, 18, 0, 0, tzinfo=UTC),
            personal_rating=4,
            surf_condition_rating=5,
            wave_size="chest-head",
            comment="Great waves!",
        )
        results = _import_csv(user, utc_spot, update_mode=True)

        assert results["sessions_merged"] == 1
        manual.refresh_from_db()
        assert manual.total_waves == 20
        assert manual.personal_rating == 4

    # --- Overlap with tracking → skip ---

    def test_csv_creates_despite_overlap_with_tracking(self, user, utc_spot):
        """Existing tracked session in range → creates new (different session)."""
        SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=datetime(2025, 10, 11, 18, 0, 0, tzinfo=UTC),
            distance=5.0,
            elapsed_time=timedelta(hours=1),
            has_tracking_import=True,
        )
        results = _import_csv(user, utc_spot, update_mode=False)

        assert results["sessions_created"] == 1
        assert results["sessions_merged"] == 0
        assert SurfSession.objects.filter(user=user, surfspot=utc_spot).count() == 2

    def test_csv_creates_despite_overlap_with_tracking_update_mode(
        self, user, utc_spot
    ):
        """Existing tracked session in range, update_mode → creates new."""
        SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=datetime(2025, 10, 11, 18, 0, 0, tzinfo=UTC),
            distance=5.0,
            elapsed_time=timedelta(hours=1),
            has_tracking_import=True,
        )
        results = _import_csv(user, utc_spot, update_mode=True)

        assert results["sessions_created"] == 1
        assert results["sessions_merged"] == 0

    # --- Tier 1 priority ---

    def test_tight_match_takes_priority(self, user, utc_spot):
        """Tier 1 (±5 min) match takes priority over overlap check."""
        SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=_CSV_DT,
            distance=5.0,
            elapsed_time=timedelta(hours=1),
            has_tracking_import=True,
        )
        results = _import_csv(user, utc_spot, update_mode=True)

        # Should be handled by Tier 1 (update), not overlap merge
        assert results["sessions_updated"] == 1
        assert results["sessions_merged"] == 0

    # --- Re-import lifecycle ---

    def test_reimport_after_merge_skips(self, user, utc_spot):
        """After merge, re-importing same CSV skips (session now has tracking)."""
        SurfSession.objects.create(
            user=user,
            surfspot=utc_spot,
            datetime=datetime(2025, 10, 11, 18, 0, 0, tzinfo=UTC),
            personal_rating=4,
        )
        # First import: merge
        results1 = _import_csv(user, utc_spot, update_mode=False)
        assert results1["sessions_merged"] == 1

        # Second import: skip (session now has tracking data)
        results2 = _import_csv(user, utc_spot, update_mode=False)
        assert results2["sessions_skipped"] == 1
        assert results2["sessions_merged"] == 0
        assert SurfSession.objects.filter(user=user, surfspot=utc_spot).count() == 1
