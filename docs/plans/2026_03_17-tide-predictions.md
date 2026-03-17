# Accurate Tide Predictions via pyTMD + FES2022b

## Context

Sea level data has two failure modes:
1. **Resolution** — hourly data misses actual tide extremes (high tide at 14:23 gets lost between 14:00 and 15:00 values)
2. **Accuracy** — StormGlass historical `seaLevel` returns near-constant values (ADR-007)

**Constraint**: VPS has ~4GB RAM for the entire app stack. FES2022b model files are huge if loaded naively (~10GB).

**Solution**: Two-phase architecture using manual file loading with geographic subsetting.

## Phase 0: Prototype (DONE)

Validated in Docker container (`prototypes/tide/Dockerfile`). Key results:
- **Phase A (extraction)**: 34 constituents, 1.01s, **1.4 MB peak memory**, 2.2KB JSON per spot
- **Phase B (prediction)**: 145 points (24h @ 10min), 0.07s, **0.4 MB peak memory**
- Tidal range: 2.53m at Ericeira (correct for Atlantic semi-diurnal tides)
- 4 extremes per day with exact times (HIGH 01:20, LOW 07:40, HIGH 13:50, LOW 19:50)

Critical findings:
- pyTMD's `compute.tide_elevations()` / `open_dataset()` loads all 34 global grids → OOM
- Manual file loading with xarray `.sel()` subsetting: **1.4 MB total** for all 34 files
- FES2022b uses lon 0-360 (not -180 to 180) → convert with `lon % 360`
- FES2022b units: centimeters → divide by 100 for meters
- `pyTMD.predict.time_series()` works with xr.Dataset of complex constants (pure math)

## Architecture

### Extraction (one-time per spot, on-demand when spot added)
- Load each FES2022b constituent file individually (not pyTMD's bulk loader)
- Subset to 1-degree bounding box around spot → ~1.4 MB peak
- Interpolate amplitude + phase to spot lat/lon via `scipy.interpolate.RegularGridInterpolator`
- Convert to complex: `amplitude * exp(-i * phase_rad)`
- Store as JSON on SurfSpot model (~2.2KB per spot)
- Runs as management command on VPS (safe at 1.4 MB)

### Prediction (daily Celery task)
- Read stored constants from `spot.tide_constituents` JSON field
- Build xr.Dataset from complex numbers (in-memory, ~2KB)
- Call `pyTMD.predict.time_series()` — pure trig, no file I/O
- 0.4 MB, 0.07s per spot
- Store results in `TidePrediction` model

### Resource isolation
Add memory limit to existing Celery worker. Both extraction (1.4 MB) and prediction (0.4 MB) are lightweight enough for existing worker. FES2022b data mounted read-only into worker container only.

Changes to `docker-compose.prod.yml`:
```yaml
celery-worker:
  deploy:
    resources:
      limits:
        memory: 512M
  volumes:
    - ./data/ocean/fes2022b:/data/fes2022b:ro
```

## Phase 1: Implementation

### 1. Add pyTMD dependency

**File**: `services/surfhub/pyproject.toml` — add `"pyTMD>=3.0.4"`, `"h5py"`, `"netCDF4"`, `"scipy"`

### 2. Add `tide_constituents` field to SurfSpot

**File**: `services/surfhub/surf/models.py`

```python
tide_constituents = models.JSONField(
    null=True, blank=True,
    help_text="FES2022b harmonic constants: {constituent: [real, imag], ...}"
)
```

### 3. `TidePrediction` model

**File**: `services/surfhub/weather/models.py`

```
TidePrediction
  surfspot   FK → SurfSpot (CASCADE, related_name="tide_predictions")
  datetime   DateTimeField (UTC)
  height     FloatField (meters MSL)
  is_high    BooleanField (default=False)
  is_low     BooleanField (default=False)

  Meta:
    UniqueConstraint(fields=["surfspot", "datetime"])
    ordering = ["datetime"]
    Index(fields=["surfspot", "datetime"])
```

~144 rows/day/spot, ~10k rows steady-state for 10 spots.

### 4. Tide service

**New file**: `services/surfhub/weather/tide.py`

Two functions (ported from validated `prototypes/tide_prototype.py`):

- **`extract_constituents(lat, lon, model_dir)`** → `dict` — loads FES2022b files individually with subsetting, interpolates, returns complex constants
- **`predict_tide_heights(constituents_dict, start_utc, days=8, resolution_min=10)`** → `list[dict]` — pure math prediction from stored constants
- **`_mark_extremes(heights)`** — compare neighbors for high/low

Settings in `base.py`: `TIDE_MODEL_DIR = os.environ.get("TIDE_MODEL_DIR", "/data/fes2022b")`

### 5. Management command for extraction

**New file**: `services/surfhub/surf/management/commands/extract_tide_constituents.py`

```bash
python manage.py extract_tide_constituents          # spots missing constituents
python manage.py extract_tide_constituents --all     # force re-extract all
python manage.py extract_tide_constituents --spot-id 42
```

### 6. Celery tasks

**File**: `services/surfhub/weather/tasks.py`

- `update_tide_predictions()` — orchestrator, dispatches per-spot with 1s stagger
- `compute_tide_for_spot(spot_id, days=8)` — reads constants, predicts, bulk upserts
- `cleanup_old_tide_predictions()` — delete rows older than 2 days

### 7. Periodic task registration

- `update_tide_predictions`: daily 2:00 UTC
- `cleanup_old_tide_predictions`: daily 2:30 UTC

### 8. Docker changes

- `docker-compose.prod.yml`: memory limit + volume mount on celery-worker
- `docker-compose.yml`: same volume mount for dev
- `.envs/.app.dev` + `.envs/.app.prod`: `TIDE_MODEL_DIR=/data/fes2022b`

### 9. Forecast integration

**File**: `services/surfhub/surf/services/forecast.py` — `serialize_forecast_day()` adds:
- `tide`: `[{hour, height}, ...]` (~144 points)
- `tide_extremes`: `[{type, hour, height, time_label}, ...]`

### 10. Frontend update

**File**: `services/surfhub/theme/static_src/js/conditions-viz.js`
- `renderTimeSlider()`: 144-point smooth curve from `data.tide`
- `tideExtremes`: read `data.tide_extremes` (pre-computed)
- Interpolate slider position from fine-grained points

### 11. Tests

**New file**: `services/surfhub/weather/tests/test_tide.py`

- `test_mark_extremes`, `test_predict_from_stored_constants`, `test_tide_prediction_model`
- `test_compute_tide_for_spot_task`, `test_serialize_includes_tide`
- `test_extract_constituents_integration` (`@pytest.mark.integration`)

### 12. Documentation

- `docs/DECISIONS.md`: ADR — two-phase tide architecture
- `docs/SPEC.md`: TidePrediction model, tide_constituents field
- `CLAUDE.md`: `TIDE_MODEL_DIR`, `extract_tide_constituents` command, update Background Tasks

## NOT in scope
- Tide dimension in scoring engine (follow-up)
- Historical tide backfill
- Tide-based alerts
- Dedicated Celery queue (not needed — tasks are lightweight)

## Critical files
- `surf/models.py` — add `tide_constituents` JSONField to SurfSpot
- `weather/models.py` — new TidePrediction model
- `weather/tide.py` — extraction + prediction service
- `surf/management/commands/extract_tide_constituents.py` — extraction command
- `weather/tasks.py` — Celery tasks
- `surf/services/forecast.py` — integrate tide data
- `theme/static_src/js/conditions-viz.js` — smooth tide curve + extremes
- `docker-compose.prod.yml` — memory limit + volume mount

## Execution order
1. Dependencies (pyTMD, h5py, netCDF4, scipy)
2. `tide_constituents` field on SurfSpot + migration
3. `TidePrediction` model + migration
4. `weather/tide.py` (from prototype)
5. `extract_tide_constituents` management command
6. Docker changes (volume mount, memory limit, env var)
7. Run extraction for all spots
8. Celery tasks + periodic registration
9. Tests
10. Forecast integration
11. Frontend update
12. Docs

## Verification
1. `python manage.py extract_tide_constituents --all` — verify constants stored
2. `compute_tide_for_spot(spot_id)` — check TidePrediction rows
3. `pytest weather/tests/test_tide.py`
4. `docker stats` — verify worker stays under 512M
5. Spot detail page — smooth tide curve with accurate extremes
6. `pytest .` from `services/surfhub/`
