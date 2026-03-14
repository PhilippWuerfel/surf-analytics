# Production Runbook: Timezone Migration

One-time migration to fix timestamps stored as local-as-UTC to true UTC.

**Scope**: OpenMeteo weather data (328K rows) + Garmin session timestamps (~200 rows).
StormGlass weather data is already correct UTC — no action needed.

**Prerequisites**: All code from `mvp-recommendation` branch deployed (timezone fixes,
template changes, view UTC conversion, CSV parser fix). The management commands
must exist on the server before running.

---

## Pre-flight

```bash
# SSH into VPS
ssh dev@surfpulse.eu

# Verify commands exist
docker compose exec surfhub uv run python manage.py fix_weather_timezone --help
docker compose exec surfhub uv run python manage.py fix_session_timezone --help
```

## Step 1: Database Backup

```bash
# Full DB dump before any changes
docker compose exec db-postgres pg_dump -U surfhub surfhub \
  > backup_pre_tz_$(date +%Y%m%d_%H%M%S).sql

# Verify backup is non-empty
ls -lh backup_pre_tz_*.sql
```

## Step 2: Fix Weather Timestamps (OpenMeteo)

Shifts ~328K OpenMeteo rows from local-as-UTC to true UTC.
Groups by UTC offset and applies one UPDATE per group.

```bash
# Dry-run first — review output, check row counts and offsets
docker compose exec surfhub uv run python manage.py fix_weather_timezone \
  2>&1 | tee fix_weather_tz_dryrun_$(date +%Y%m%d_%H%M%S).log

# If dry-run looks correct, apply
docker compose exec surfhub uv run python manage.py fix_weather_timezone --apply \
  2>&1 | tee fix_weather_tz_apply_$(date +%Y%m%d_%H%M%S).log
```

**What to check in dry-run output**:
- Row count per spot matches expectations
- Offsets are reasonable (CET=1h, CEST=2h, WET=0h, WEST=1h)
- No collision warnings at DST boundaries

## Step 3: Fix Session Timestamps

Shifts ~200 Garmin session rows from local-as-UTC to true UTC.

```bash
# Dry-run first
docker compose exec surfhub uv run python manage.py fix_session_timezone \
  2>&1 | tee fix_session_tz_dryrun_$(date +%Y%m%d_%H%M%S).log

# If dry-run looks correct, apply
docker compose exec surfhub uv run python manage.py fix_session_timezone --apply \
  2>&1 | tee fix_session_tz_apply_$(date +%Y%m%d_%H%M%S).log
```

**What to check in dry-run output**:
- Session count per spot
- Offsets match spot timezone (e.g., Guethary = Europe/Paris, Salinas = Europe/Madrid)
- Zero collision warnings

## Step 4: Verification

```bash
# Quick DB check: session times should be shifted back by 1-2h vs before
docker compose exec surfhub uv run python manage.py shell -c "
from surf.models import SurfSession
for s in SurfSession.objects.order_by('-datetime')[:5]:
    print(f'{s.surfspot.name}: {s.datetime} (stored UTC)')
"
```

**Manual checks in the UI** (https://surfpulse.eu/):
- Open a known session detail — datetime should show spot-local time (e.g., "5:37 PM CET")
- Hourly weather timeline should align with session time (same hours as before migration,
  since both weather and session data shifted by the same amount)
- Spot detail forecast should show spot-local hours (not UTC)
- Session list should show "UTC" label next to times

## Rollback

If something goes wrong:

```bash
# Restore from backup
docker compose exec -T db-postgres psql -U surfhub surfhub < backup_pre_tz_YYYYMMDD_HHMMSS.sql
```

Note: rollback reverts ALL DB changes, not just timezone fixes. If other data was
written between backup and rollback, it will be lost.

## Post-migration

- Keep log files for reference
- Keep DB backup for at least 1 week
- Monitor for user-reported time display issues
- The `fix_weather_timezone` and `fix_session_timezone` commands are idempotent-safe:
  running them again on already-fixed data will show 0h offsets in dry-run
