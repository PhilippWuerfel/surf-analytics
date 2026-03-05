# Fix Weather Data Bugs: Timezone Offset + StormGlass Fetch Boundary

## Context

Two bugs found during investigation of 79 "unmatched" sessions in notebook 22:

**Bug 1 -- OpenMeteo timezone offset (affects 328K rows)**
OpenMeteo API is called with `timezone: "auto"`, which returns timestamps in the spot's local timezone (e.g. `T14:00` = 14:00 Madrid time). The parsing code treats these naive timestamps as UTC via `timezone.make_aware()`. Result: all OpenMeteo data is shifted by the spot's UTC offset (1h for Spain winter, 2h for Spain summer, 1h for Portugal summer). Confirmed empirically: DB stores `auto` swell values, not UTC values.

StormGlass data is NOT affected -- it returns UTC timestamps with "Z" suffix.

**Bug 2 -- StormGlass fetch boundary (affects 6 sessions)**
When `analyze_historical_data_gaps` batches missing dates and the session date is the last day in a batch, StormGlass returns only the midnight row (00:00) for that day. The gap analysis then sees 1 row and marks the date as "covered". Sessions at 11:00-15:00 can't match to a 00:00 weather row.

## Plan

### Step 1: Fix OpenMeteo timezone -- request UTC explicitly

**File:** `services/surfhub/weather/services.py`

Change `"timezone": "auto"` to `"timezone": "UTC"` in both API methods:
- `_get_marine_data()` (line 151)
- `_get_weather_data()` (line 173)

This is the root cause fix. New data will be stored correctly. No parsing changes needed -- the code already assumes timestamps are UTC, which will now be true.

Also fix the same issue in `normalize_raw_data()` (line 285-290). The `timezone.make_aware(dt.replace(tzinfo=None))` pattern strips and re-adds timezone info unnecessarily. After forcing UTC from the API, the timestamps will be naive (no "Z"), so `make_aware` correctly adds UTC. This path is fine as-is but should be documented.

### Step 2: Fix gap analysis -- check hourly coverage, not just existence

**File:** `services/surfhub/weather/tasks.py`

Change the gap check (lines 193-195) from:
```python
has_weather_data = WeatherData.objects.filter(
    surfspot=spot, datetime__date=session_date
).exists()
```

To require minimum hourly coverage (e.g. >= 12 rows):
```python
weather_count = WeatherData.objects.filter(
    surfspot=spot, datetime__date=session_date
).count()
has_sufficient_weather = weather_count >= 12
```

12 rows = half a day. This catches the boundary case (1 row) while not re-fetching dates with minor gaps.

### Step 3: Data migration -- shift existing OpenMeteo timestamps

**File:** New management command `services/surfhub/weather/management/commands/fix_weather_timezone.py`

Strategy: shift all existing OpenMeteo timestamps by each spot's UTC offset.

Approach:
- Use `timezonefinder` library to derive timezone from spot coordinates (lat/lng)
- For each spot, determine the UTC offset at each stored timestamp (handles DST transitions)
- Subtract the offset to convert local-stored-as-UTC back to true UTC
- Use bulk update for performance

Edge case: after shifting, some rows may collide on the unique constraint `(surfspot, source, datetime)` if the shift aligns a row with an existing one. Handle with `ON CONFLICT` / ignore duplicates.

The command should:
1. Be idempotent (safe to re-run)
2. Print a dry-run summary first (spots, row counts, offsets)
3. Require `--apply` flag to actually write
4. Add `timezonefinder` as a dependency in `services/surfhub/pyproject.toml`

### Step 4: Re-fetch incomplete StormGlass data

After Step 2 is deployed, re-run `analyze_historical_data_gaps` task. It will now detect the 6 dates with only 1 weather row and trigger StormGlass re-fetches.

### Step 5: Update tests

**File:** `services/surfhub/weather/tests/test_unit.py`

- Update mock response timestamps from `"2025-07-16T00:00:00Z"` to `"2025-07-16T00:00"` (no "Z", matching real UTC API response format)
- Add test for gap analysis: verify a date with 1 weather row is considered incomplete

### Step 6: Update notebook discovery cell

**File:** `prototypes/analysis/notebooks/22_recommendation_derive_spot_preferences.ipynb`

Simplify the data discovery cell based on findings -- the current version has overlapping logic. Combine into one clear output.

## Files to modify

| File | Change |
|------|--------|
| `services/surfhub/weather/services.py` | `timezone: "auto"` -> `"UTC"` (2 locations) |
| `services/surfhub/weather/tasks.py` | Gap check: `exists()` -> `count() >= 12` |
| `services/surfhub/weather/management/commands/fix_weather_timezone.py` | New: shift OpenMeteo timestamps to true UTC |
| `services/surfhub/pyproject.toml` | Add `timezonefinder` dependency |
| `services/surfhub/weather/tests/test_unit.py` | Update mock timestamps, add gap analysis test |
| `prototypes/analysis/notebooks/22_recommendation_derive_spot_preferences.ipynb` | Simplify discovery cell |

## Verification

1. Run existing tests: `docker compose exec surfhub uv run pytest weather/`
2. Verify API response: `curl` OpenMeteo with `timezone=UTC`, confirm timestamps are naive UTC
3. After deploying Step 1: check new DB rows have correct UTC values by comparing with `timezone=UTC` API call
4. After Step 2: run `analyze_historical_data_gaps` and verify it detects the 6 incomplete dates
5. After Step 4: verify all 6 sessions now match weather data in notebook 22

## Execution notes

- **Steps 1-2**: Auto-accept, straightforward code changes
- **Before Step 3**: BACKUP THE DATABASE FIRST (`pg_dump`), then test the migration command in Docker before running on production
- **Step 3**: Dry-run first (`--dry-run`), review output, then `--apply`
- **Step 4**: Run in Docker environment first to verify

## Unresolved questions

None -- both decisions resolved (single PR, shift timestamps).
