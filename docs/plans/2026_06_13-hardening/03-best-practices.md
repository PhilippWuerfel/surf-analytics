# Coding Best Practices & Robustness

Part of the [hardening initiative](00-overview.md). Excludes security (→ [`01`](01-security.md))
and DRY/dead-code (→ [`02`](02-dry-and-dead-code.md)). All paths relative to `services/surfhub/`.
Rollout order is in [`04-implementation-plan.md`](04-implementation-plan.md).

---

## 1. Robustness

### B1 — External HTTP calls have no `timeout` (can hang Celery workers forever) — 🟠

**Problem.** `weather/services.py:159, 182, 437` — every call omits `timeout=`:
```python
response = self.session.get(self.MARINE_URL, params=query_params)   # no timeout
```
This covers Open-Meteo Marine, Open-Meteo Weather, and StormGlass.

**Reasoning.** `requests` has no default socket timeout. A hung upstream connection blocks the
worker indefinitely; with `CELERY_WORKER_MAX_TASKS_PER_CHILD = 50` and staggered per-spot fetches,
one stalled request can wedge a worker (and there are no Celery time limits — see T2).

**Fix.** A module constant, applied to every call (connect, read):
```python
REQUEST_TIMEOUT = (5, 30)
response = self.session.get(self.MARINE_URL, params=query_params, timeout=REQUEST_TIMEOUT)
```
(Or mount an adapter on `self.session` so the default applies everywhere.)

---

### B2 — `_parse_int` used for a `FloatField`, silently truncating wave length — 🟠

**Problem.** `surf/services/garmin.py:102`
```python
activity_data["longest_wave"] = self._parse_int(row.get("Longest Wave"))
```
But `surf/models.py:336` is `longest_wave = models.FloatField(...)` ("longest wave in metres").

**Reasoning.** Garmin reports longest wave with decimals; `_parse_int` does
`int(float("12.4")) → 12`, discarding precision on **every** CSV import. Other distance/speed
fields correctly use `_parse_float`.

**Fix.**
```python
activity_data["longest_wave"] = self._parse_float(row.get("Longest Wave"))
```
Add a regression test importing a row with `Longest Wave = 12.4` and asserting `== 12.4`.

---

### B3 — Broad `except Exception` masking real errors — 🟠

**Problem.** `surf/services/forecast.py:30-32`
```python
try:
    constituents = spot.tide_constants.data
except Exception:
    return None
```

**Reasoning.** The only expected error is `TideConstituent.DoesNotExist` (the related descriptor);
catching everything hides programming/DB errors as "no tide data." The same anti-pattern hides the
`AttributeError` in `get_nowcast` (X2). The correct narrow form is already used at
`forecast.py:482`.

**Fix.**
```python
except TideConstituent.DoesNotExist:
    return None
```

---

### B4 — Naive `datetime.now()` violates the UTC standard — 🟠

**Problem.** Two sites use naive local time (`.claude/rules/backend.md`: *"All timestamps stored in
true UTC… never `make_aware(naive)` without specifying tz"*):
- `surf/services/garmin.py:222` — `datetime=activity_data.get("datetime") or datetime.now()`
  stores a naive datetime into a `USE_TZ=True` field whenever a CSV row has no parseable date.
- `weather/services.py:426` — `end_time = datetime.now() + timedelta(hours=hours)` sent to
  StormGlass as the forecast window end.

**Reasoning.** With `USE_TZ=True`, naive datetimes are interpreted as UTC and produce wrong
timestamps; for the API window it sends the wrong absolute time.

**Fix.** Use `django.utils.timezone.now()` in both places.

---

## 2. ORM / performance

> These are correctness-adjacent perf fixes. Profile on a seeded DB before/after where noted.

### P-ORM1 — N+1 in `analyze_historical_data_gaps` — 🟡

**Problem.** `weather/tasks.py:143-148` re-queries a `SurfSpot` per `spot_id` inside the loop:
```python
spot = (SurfSession.objects.select_related("surfspot")
        .filter(surfspot_id=spot_id).first().surfspot)
```
and the earlier pass loads *all* sessions to build date sets.

**Fix.** Collect the spot in the first pass; use `values_list("surfspot_id", "datetime")` instead
of loading full session objects (mirrors the lean `_get_log_spot_dates` at `tasks.py:551`).

---

### P-ORM2 — `datetime__date=` defeats the index — 🟡

**Problem.** `weather/tasks.py:155, 281` (and similar in `signals.py` / tide tasks):
```python
WeatherData.objects.filter(surfspot=spot, datetime__date=session_date).count()
```

**Reasoning.** `datetime__date=` wraps the column in `DATE()`, so the
`(surfspot, source, datetime)` index can't serve the predicate, and SQLite vs Postgres disagree on
`__date` timezone semantics.

**Fix.** Use a half-open UTC range so the index prefix applies:
```python
WeatherData.objects.filter(
    surfspot=spot, datetime__gte=day_start, datetime__lt=next_day,
)
```

---

### P-ORM3 — `find_overlapping_session` loads every session into Python — 🟡

**Problem.** `surf/services/merge.py:55-65` materializes *all* sessions for a spot, then filters in
Python — on every session create/edit and every CSV row (`garmin.py:365`).

**Reasoning.** O(rows × sessions); a CSV import of a busy spot becomes quadratic. Overlap can't be
fully expressed in SQL (variable `elapsed_time`), but the candidate set can be bounded first.

**Fix.** Pre-filter to a bounded datetime window before the Python overlap loop:
```python
qs = SurfSession.objects.filter(
    user=user, surfspot=spot,
    datetime__range=(start_dt - MAX_SESSION_DURATION, start_dt + duration),
)
```

---

### P-ORM4 — `.count()`/`.exists()` then re-query — 🟡

**Problem.**
- `surf/views.py:520` (`session_bulk_delete`): `.count()` then `.delete()` — two queries;
  `.delete()` already returns the count.
- `surf/tasks.py:29` and `weather/tasks.py:56`: `.exists()` then iterate the *same* queryset — a
  redundant extra query (and `weather/tasks.py:56` re-evaluates the qs twice).

**Fix.**
```python
deleted, _ = sessions.delete()      # use the returned count
...
rows = list(weather_data_list)      # evaluate once, then check `if not rows`
```

---

### P-ORM5 — `home` recent-spots query loses ordering — 🟡

**Problem.** `surf/views.py:66-74`
```python
recent_spot_ids = SurfSession...values_list("surfspot_id", flat=True)[:5]
recent_spots = SurfSpot.objects.filter(id__in=recent_spot_ids)
```

**Reasoning.** `filter(id__in=...)` doesn't preserve the `-datetime` recency order, so "recent
spots" render in arbitrary PK order.

**Fix.** Re-order in Python by `recent_spot_ids`, or annotate with the max session datetime and
`order_by` it.

---

## 3. Transactions & Celery

### T1 — `convert_spot_check_to_session` is not atomic — 🟡

**Problem.** `surf/views.py:901-935` does `session.save()` then `spot_check.delete()`.

**Reasoning.** A failure between the two leaves a duplicate session and an orphaned spot check.
(`merge_spots.py:149` already wraps its writes in `transaction.atomic` — good pattern to match.)

**Fix.**
```python
with transaction.atomic():
    session.save()
    spot_check.delete()
```

---

### T2 — No Celery task time limits; inconsistent retry config — 🟡

**Problem.** `base.py` sets no `CELERY_TASK_TIME_LIMIT` / `CELERY_TASK_SOFT_TIME_LIMIT`. Combined
with B1, a task can run unbounded. Retry config is inconsistent: weather tasks use
`bind=True, max_retries=...` and retry only on transient errors; `surf/tasks.py` tasks are plain
`@shared_task` with no retry. No `acks_late` anywhere.

**Fix.** Set global limits in `base.py` and standardize decorators:
```python
CELERY_TASK_SOFT_TIME_LIMIT = 120
CELERY_TASK_TIME_LIMIT = 180
```
Consider `acks_late=True` + `task_reject_on_worker_lost` for the idempotent tasks (most here are),
so a killed worker re-runs rather than loses the task.

---

## 4. Maintainability

### M-1 — Magic numbers should be named constants — ⚪

**Problem.** `12` (min hourly rows/day) duplicated across `weather/tasks.py:159,284`; scoring
tuning constants `/20.0`, `5.0`, floor `0.001` (`scoring.py:226,258,269`); session window
`timedelta(hours=1)` (`surf/tasks.py:46`).

**Fix.** Promote to named module constants (e.g. `MIN_HOURLY_ROWS_PER_DAY = 12`) — shared where
duplicated.

---

### M-2 — Inconsistent logging style — ⚪

**Problem.** `surf/tasks.py` / `users/tasks.py` use eager f-strings (`logger.error(f"...{e}")`)
while `weather/tasks.py` / `signals.py` use lazy `%s` interpolation.

**Reasoning.** Lazy `%s` skips string formatting when the log level is disabled.

**Fix.** Standardize on `logger.error("... %s", e)`.

---

## 5. Testing gaps (add coverage alongside the fixes)

Coverage is strong on scoring, tide math, analytics collection, CSV merge tiers, and forecast
serialization. Notable untested critical paths:

1. **Authorization at the view layer** *(highest value)* — no test that a non-owner is rejected by
   `spot_edit`/`spot_delete`/`spot_csv_upload`/`session_create` on a private spot, nor that
   `can_edit_spot`'s "public spot → staff only" rule holds. Guards **Z1** and the whole authz model.
2. **`convert_spot_check_to_session`** — the save-then-delete flow and the overlap-abort branch
   (guards **T1**).
3. **`merge_spots`** management command — high blast radius, currently untested.
4. **Garmin numeric mapping** — a CSV with `Longest Wave = 12.4` asserting `== 12.4` (guards **B2**).
5. **Email verification expiry + resend** flow (guards **A2/A3**).
6. **`get_nowcast`** — the missing-method bug (X2) survived precisely because it was untested.
