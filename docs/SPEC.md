# System Specification

Last updated: 2026-03-25

Central source of truth for how the system works. Update this when features change system behavior or data models.

---

## 1. Authentication & Users

### CustomUser Model (`users/models.py`)
- Email-based authentication (`USERNAME_FIELD = "email"`, no username)
- Fields: `email` (unique), `first_name`, `last_name`, `preferred_units` (metric/imperial), `email_verified`, `email_verification_token`
- New users are created inactive, activated via email verification link
- Password reset via Django's built-in flow

### Auth Flow
1. User signs up with email + password -> account created as inactive
2. Verification email sent with token link
3. User clicks link -> account activated, token cleared
4. Login via email + password

### User Settings
- Preferred units (metric/imperial) - affects all data display
- Wind speed unit override (km/h, mph, m/s, knots) - overrides system default for speed fields; blank = follows metric/imperial default
- Name fields (first_name, last_name)

---

## 2. Surf Spots

### SurfSpot Model (`surf/models.py`)
- Core: `name`, `latitude` (6 decimal places), `longitude` (6 decimal places), `region` (free text), `country` (django-countries), `description`, `break_type` (beach/point/reef)
- Owned by `created_by` user (ForeignKey)
- Unique constraint: one spot per name + coordinates per user

### Visibility
- `visibility`: `private` (default) or `public`
- Private spots: only visible to owner. Public spots: visible to all users, editable only by admins (`is_staff`)
- Public spots created via Django Admin only

### User Condition Preferences (`UserSurfSpotPreferences`)
Per-user, per-spot preference model (`unique_together = [user, spot]`):
- **Favorite**: `is_favorite` (boolean, default False) — marks spot as user favorite
- **Sea level**: `best_sea_level_min/max` (meters), `best_sea_level_any` (boolean)
- **Tide**: `best_tide` (low, low-mid, mid, mid-high, high, any)
- **Swell**: `best_swell_direction_min/max` (degrees 0-360), `best_swell_size_min/max` (meters), `best_swell_wave_period_min/max` (seconds)
- **Wind**: `best_wind_direction_min/max` (degrees 0-360), `best_wind_speed_min/max` (km/h)
- **Dimension weights**: `weight_swell_direction`, `weight_swell_size`, `weight_swell_period`, `weight_wind_direction`, `weight_wind_speed`, `weight_tide` (non-nullable floats, stored as 0-100 percentages, default from `DEFAULT_WEIGHTS` in `scoring.py`)
- **Auto-derive flags**: `auto_derive_preferences` (boolean, default True) — Celery derives condition ranges; `auto_derive_weights` (boolean, default True) — Celery resets weights to defaults

Helper methods handle 360-degree wraparound for direction ranges via shared `_is_in_range(value, min_attr, max_attr, circular=False)`:
- `is_swell_direction_in_range(direction)` — circular
- `is_wind_direction_in_range(direction)` — circular
- `is_swell_size_in_range(size)` — linear
- `is_swell_wave_period_in_range(period)` — linear
- `is_wind_speed_in_range(speed)` — linear

Computed properties: `best_tide_phase_min` / `best_tide_phase_max` — derive tide phase range (0.0=low, 1.0=high) from the categorical `best_tide` field via `TIDE_PHASE_RANGES` in `scoring.py`.

Convenience classmethod: `UserSurfSpotPreferences.for_user_spot(user, spot)` — get-or-create preferences for a user-spot pair.

Preferences are managed exclusively via the **Insights tab** on spot detail (HTMX inline editing), not on spot create/edit forms. The edit form has two sections: Condition Ranges and Dimension Weights, each with its own auto-derive toggle.

**Auto-derive behavior**: When an auto-derive flag is ON, the corresponding inputs are disabled in the UI. On save, the server ignores missing POST data and writes derived values server-side (condition ranges via `derive_spot_preferences()`, weights via `DEFAULT_WEIGHTS`). Celery tasks (`derive_all_preferences`, `derive_all_weights`) periodically update opted-in preferences.

**Auto-suggest**: `derive_spot_preferences()` service calculates suggested values from session weather data (P10-P90 percentiles + tolerance). Requires minimum 5 positive observations. Populates the edit form in-memory as a suggestion — user reviews and clicks Save to persist. Auto-derive flags are temporarily unchecked so inputs are enabled for review.

### Session-Based Stats (`SurfSpotSessionStats`)
Aggregated condition statistics per user per spot (`unique_together = [spot, user]`), stored in `SurfSpotSessionStats` model. Calculated by `update_spot_session_stats` Celery task.

5 metrics, each with 4 fields (avg min/max + true min/max):
- **Swell direction** (degrees): `swell_direction_avg_min/avg_max/true_min/true_max`
- **Swell size** (meters): `swell_size_avg_min/avg_max/true_min/true_max`
- **Swell wave period** (seconds): `swell_wave_period_avg_min/avg_max/true_min/true_max`
- **Wind direction** (degrees): `wind_direction_avg_min/avg_max/true_min/true_max`
- **Wind speed** (km/h): `wind_speed_avg_min/avg_max/true_min/true_max`

Plus `sessions_count` and `last_updated`. Avg = mean of per-session extremes. True = global min/max across all sessions. Provides empirical condition ranges from the user's actual sessions.

### Spot Favorites
- Toggle via star icon (HTMX POST to `spot_favorite_toggle`), stored as `UserSurfSpotPreferences.is_favorite`
- Shown in spot list, spot map, and spot detail header
- Favorites sorted to top in spot list (client-side via Alpine.js)
- Visibility filter dropdown includes "Favorites" option (client-side filtering)

### Spot CRUD
- Create: name, coordinates (interactive map), region, country, break type, description
- Edit: all fields except latitude/longitude (immutable after creation). No condition preferences — those are managed via Insights tab.
- Delete: cascades to WeatherData and sessions
- List: filterable by name, region, country, visibility/favorites (Alpine.js client-side); favorites sorted to top. "+ Add Spot" button in toolbar. Private spots show lock icon.
- Map (`/map/`): top-level nav item, interactive Leaflet.js view, same filters as list. "+ Add Spot" in toolbar. Private spots show lock icon in popup.

### Spot Detail — Insights Tab
- **AnglePicker**: Interactive Leaflet map widget showing swell (blue) and wind (teal) direction windows. Readonly in display mode, editable with draggable handles in edit mode. Built-in Leaflet L.Control legend.
- **My Optimal Conditions**: HTMX inline editing. Display mode shows preference summary + "Edit" link. Edit mode shows AnglePicker + all preference fields. Saves via HTMX POST without page reload.
- **CTA logic** (no preferences set): <5 positive observations → "Set Your Optimal Conditions" button. >=5 positive observations → "Auto-suggest from X Observations" button. Positive observations = sessions (unless rated <=3) + spot checks rated >=4, matched to weather data. Threshold computed by `get_suggest_threshold_context()`.
- **Condition Charts** (6 Plotly charts): Merge sessions + spot checks into unified visualizations colored by rating bucket. Charts: swell height histogram, swell direction polar, swell scatter (period vs height), wind gust histogram, wind direction polar, wind scatter (direction vs speed).
  - **Rating buckets**: favorite (emerald-700), good 4-5 (emerald-500), neutral 3 (gray-400), poor 1-2 (violet-500), unrated (blue-500). Color-blind friendly purple-grey-green palette. Favorites override rating — a favorite session always goes into the "favorite" bucket.
  - **Histograms**: Stacked bars by rating bucket (`barmode: 'stack'`). Best range shown as shaded region.
  - **Polar charts**: Stacked barpolar by rating bucket. Best range shown as dashed arc trace.
  - **Scatter plots**: Points colored by rating with distinct markers for sessions (circle) vs spot checks (diamond). Clickable — navigates to session/check detail. Best range shown as shaded rectangle.
  - **Legend**: Shared HTML legend above charts (not per-chart Plotly legends). Shows rating color key + session/check count.
  - **Best ranges**: Only best-range colors vary by chart type (blue tint for swell, teal tint for wind). Bar/polar fills use unified rating colors across all charts.
  - **JS**: `condition-charts.js` (renamed from `session-charts.js`)

---

## 3. Surf Sessions

### SurfSession Model (`surf/models.py`)
- Links to `surfspot` (FK) and `user` (FK)
- `datetime` (DateTimeField) - when the session happened
- Unique constraint: one session per (surfspot, datetime, user)

### Wave Size
- `wave_size` (CharField, optional) - body-relative scale: flat, knee-waist, waist-chest, chest-head, overhead+
- Displayed as badge in session list and detail views

### Ratings (1-5 stars each)
- `crowd_rating` - how crowded was it
- `surf_condition_rating` - how good were the conditions
- `personal_rating` - overall personal experience
- `comment` (max 500 chars)

### Smartwatch Tracking Data
- `has_tracking_import` (boolean) — explicit flag set when smartwatch data is imported, used for merge eligibility
- `distance` (km), `avg_speed` / `max_speed` / `avg_surf_speed` (km/h)
- `session_time` / `elapsed_time` / `moving_time` / `surf_time` (DurationField)
- `total_waves` (int), `longest_wave` (float), `surf_distance` (km)
- `favorite` (boolean), `title` (max 100 chars)

### CSV Import
- Garmin "Activities Summary" CSV format
- Parsed by `process_garmin_csv_upload_for_spot()` in `surf/services/garmin.py`
- Handles German decimal format (comma separator)
- Filters for "Surfing" activity type only
- Update mode checkbox: controls whether previously imported sessions are updated with newer data
- File validation: .csv only, max 5MB
- **Matching tiers**:
  1. **Near-duplicate (±5 min)**: If match has tracking data → re-import (skip, or update with checkbox). If match has no tracking data → auto-merge (always).
  2. **Time-range overlap**: If a manually logged session's datetime falls within the activity's `[start, start + elapsed_time]` and has no tracking data → auto-merge (always). If overlap already has tracking data → fall through to create.

### Session Auto-Merge
- Generic overlap detection in `surf/services/merge.py`
- Tracking data detection via `has_tracking_data()` which checks the `has_tracking_import` flag
- When two sessions at the same spot overlap in time and have **complementary data** (one has tracking metrics, the other has manual ratings), they are automatically merged
- **Merge rules**: user fields (ratings, comments, wave_size) and tracking fields (distance, speed, waves, times) are copied from the absorbed session where the kept session has no value; existing values are never overwritten
- **Datetime**: updated to the more precise source (the session with tracking data)
- **Triggers**: after session create, session edit, spot-check-to-session conversion, and CSV import (always for merge; checkbox only for re-import updates)
- **No merge** when both sessions have tracking data or neither does
- **Overlap warning**: when two manual sessions overlap (neither has tracking), the user is warned with a link to the existing session

### Session CRUD
- Create: manual entry (title, datetime, elapsed_time, total_waves, ratings, comment, favorite)
- Edit: same fields as create
- Delete: single or bulk (Alpine.js multi-select)
- List: filterable by spot, title, favorite; sortable by datetime, spot, title, ratings
- Detail: shows session data + hourly weather context (1h before session to session end, max 5h display)

### SurfLogBase (Abstract Model)
- Shared abstract base for `SurfSession` and `SurfSpotCheck`
- Common fields: `datetime`, `crowd_rating`, `surf_condition_rating`, `wave_size`, `comment`, `created_at`, `updated_at`
- `SurfSession` and `SurfSpotCheck` each define their own `surfspot` and `user` FKs (preserves existing `related_name` values)
- Abstract = code-only refactor, no SQL changes to existing `surf_surfsession` table

## 3b. Spot Checks

### SurfSpotCheck Model (`surf/models.py`)
- Inherits from `SurfLogBase` (shared fields: datetime, ratings, wave_size, comment)
- Links to `surfspot` (FK, related_name=`"checks"`) and `user` (FK, related_name=`"spot_checks"`)
- Unique constraint: one check per (surfspot, datetime, user)
- No extra fields beyond the base for MVP

### Spot Check CRUD
- Create: from spot detail (Quick Check button) or home page quick-check cards
- Form fields: datetime (pre-filled with now in spot-local tz), wave_size, surf_condition_rating, crowd_rating, comment
- Detail: check overview + hourly weather context (+-1h around check time)
- Edit/Delete: owner only; delete redirects to HTTP_REFERER (fallback: spot_detail)
- Convert to session: pre-fills SurfSessionForm with check data, creates session + deletes check on POST

### UX Entry Points
- **Home page**: horizontal scrollable quick-check spot cards (favorites first, then recent session spots)
- **Spot detail**: "Quick Check" amber pill button alongside spot title (always visible)
- **Session list**: separate "Spot Checks" section below sessions
- **Spot detail Log tab**: "Spot Checks" section below sessions list

### Spot Check URLs
- `/spots/<id>/spot-checks/create/` - Create check for spot
- `/spot-checks/<id>/` - Check detail + weather
- `/spot-checks/<id>/edit/` - Edit check
- `/spot-checks/<id>/delete/` - Delete check (POST)
- `/spot-checks/<id>/convert/` - Convert check to session

---

## 4. Weather Data

### WeatherData Model (`weather/models.py`)
- Links to `surfspot` (FK, cascade delete) and `source` (FK to Source model)
- `datetime` (DateTimeField)
- Unique constraint: one record per (surfspot, source, datetime)

### Data Fields
**Wave data**: `wave_height/direction/period`, `swell_wave_height/direction/period`, `secondary_swell_wave_height/direction/period`, `wind_wave_height/direction/period/peak_period`
**Wind**: `wind_speed/direction` (multiple altitude variants), `gust`
**Environment**: `air_temperature` (multiple variants), `water_temperature`, `sea_surface_temperature`, `sea_level`, `sea_level_height_msl`, `pressure`, `cloud_cover`, `humidity`, `visibility`, `precipitation`, `current_speed/direction`

### Source Model
- `name` (char): identifies the API source (e.g., "open-meteo", "stormglass")

### Bulk Creation
- `WeatherData.create_from_open_meteo(spot, data, source)` - creates from Open-Meteo response
- `WeatherData.create_from_stormglass(spot, data, source)` - creates from StormGlass response
- Both use `bulk_create` with `update_conflicts` for upsert behavior

### TideConstituent Model (`weather/models.py`)
- OneToOne with `SurfSpot` (related_name=`"tide_constants"`)
- `data` (JSONField): FES2022b harmonic constants `{constituent: [real, imag], ...}` (~2.2KB per spot)
- `extracted_at` (DateTimeField, auto_now): when constants were last extracted
- Extracted once per spot from FES2022b netCDF files via `extract_tide_for_spot` Celery task
- Auto-triggered by `post_save` signal on SurfSpot (create or coordinate change)

### TidePrediction Model (`weather/models.py`)
- ForeignKey to `SurfSpot` (related_name=`"tide_predictions"`)
- `datetime` (DateTimeField), `height` (FloatField, meters MSL), `is_high`/`is_low` (BooleanField)
- Unique constraint: `(surfspot, datetime)`
- ~144 rows/day/spot (10-minute resolution), 8-day rolling window
- Predicted daily from stored harmonic constants via `compute_tide_for_spot` Celery task

### Tide Service (`weather/tide.py`)
- `extract_constituents(lat, lon, model_dir)` → dict: loads FES2022b files individually with geographic subsetting, interpolates to spot coordinates
- `predict_tide_heights(constituents_dict, start_utc, days, resolution_min)` → list[dict]: pure math prediction from stored constants via `pyTMD.predict.time_series()`
- `_mark_extremes(heights)` → list of (index, type) tuples: neighbor comparison for high/low detection

---

## 5. Weather Services

### WeatherServiceManager (`weather/services.py`)
Orchestrates multiple API sources through a singleton `weather_service_manager`.

### OpenMeteoWeatherService (forecast only)
- **Marine API**: `https://marine-api.open-meteo.com/v1/marine` - wave, swell, wind wave data
- **Weather API**: `https://api.open-meteo.com/v1/forecast` - wind, temperature, pressure
- Combines both APIs by aligning time series
- Free, no API key required
- Does NOT support historical data (raises `APIRequestFailedError`)

### StormGlassService (historical + forecast)
- **URL**: `https://api.stormglass.io/v2/weather/point`
- Requires `STORMGLASS_API_KEY` environment variable
- Auto-detects historical vs forecast based on date parameters
- Rate-limited (handles 429/402 errors)

### Data Flow
1. `get_forecast_from_db(spot, hours, unit_system)` - primary method used by views
   - Reads cached data from DB
   - Deduplicates by datetime (keeps most recent `created_at`)
   - Adds cardinal direction strings (N, NE, E, etc.)
   - Converts to imperial if requested
2. `fetch_and_save_forecast(spot)` - used by Celery tasks
   - Fetches from API, saves to DB via `create_from_*` methods

### Unit Conversion
- All data stored in metric
- Centralized conversion utility in `surfhub/units.py`: `get_unit_type()`, `convert_value()`, `get_unit_label()`, `get_units_for_fields()`, `resolve_wind_speed_unit()`
- All models (`WeatherData`, `UserSurfSpotPreferences`, `SurfSpotSessionStats`) use centralized utility for labels and conversion
- Wind speed unit override: `convert_value()` and `get_unit_label()` accept optional `wind_speed_unit` param to override speed field conversion independently of metric/imperial system
- Conversion driven by `CustomUser.preferred_units` + `CustomUser.preferred_wind_speed_unit`

---

## 6. Timezone Handling

### Storage
All timestamps in the database are **true UTC**. This applies to:
- `WeatherData.datetime` — forecast and historical weather records
- `SurfSession.datetime` — when the session happened
- Django's `auto_now_add` / `auto_now` fields (already UTC by default)

### Timezone Detection
`get_spot_timezone(spot)` in `surf/utils.py` derives a `ZoneInfo` timezone from spot coordinates using `TimezoneFinder` (lazy singleton, ~40MB shapefile). Returns UTC as fallback if coordinates are missing or lookup fails.

### Display Rules
| Context | Timezone shown | How |
|---------|---------------|-----|
| Spot detail (forecast, nowcast, sunrise/sunset) | Spot-local | `{% timezone spot_tz %}` template block |
| Session detail (datetime, hourly weather timeline) | Spot-local | `{% timezone spot_tz %}` template block |
| Session list, home page, session edit header | UTC with label | `\|date:"g:i A e"` shows "8:42 AM UTC" |
| Session create/edit form input | Spot-local (label in help text) | View converts to UTC on save, to spot-local on GET |

### Data Ingestion
- **Open-Meteo API**: Requests use `timezone="UTC"`, data stored as-is
- **StormGlass API**: Returns UTC, stored as-is
- **Garmin CSV import**: Parser interprets naive Garmin timestamps as spot-local time, converts to UTC via `get_spot_timezone()`
- **Manual session creation**: View interprets form datetime as spot-local, converts to UTC before saving

### Migration History
Legacy data had local-as-UTC bugs (Garmin local times stored as UTC, OpenMeteo with timezone offset). Fixed via:
- `manage.py fix_weather_timezone` — shifted 328K OpenMeteo weather rows to true UTC
- `manage.py fix_session_timezone` — shifted ~200 session rows to true UTC

---

## 7. Recommendations

### Condition Scoring (`surf/services/scoring.py`)
- Geometric weighted mean across 6 dimensions: swell direction, swell size, swell period, wind direction, wind speed, tide phase
- Each dimension scored 0-1 via Gaussian (directions) or linear (ranges) scorers
- Surfability gates: minimum swell height, minimum swell period, maximum wind speed — scores below thresholds are penalized
- User-configurable weights stored on `UserSurfSpotPreferences` (0-100 percentages, normalized at scoring time)
- `DEFAULT_WEIGHTS` is the single source of truth for weight defaults
- Tide scoring uses categorical `best_tide` mapped to phase ranges via `TIDE_PHASE_RANGES`

### SpotRecommendationService (`surf/services/recommendations.py`)
- **Current state**: Stub - returns user's own spots limited by count
- Method: `get_recommended_spots_for_user(user, limit=10)`
- Not yet used by any view. Home page uses placeholder text until scoring engine is integrated.
- See `docs/ROADMAP.md` Phase 2 for planned app integration

---

## 8. Background Tasks

### Weather Tasks (`weather/tasks.py`)
| Task | Trigger | Description |
|------|---------|-------------|
| `fetch_forecast_for_spot(spot_id, hours=168)` | On-demand (spot create, manual refresh, dispatched by orchestrator) | 7-day forecast for single spot |
| `update_spot_forecasts()` | Every 3h (Celery Beat, :15 past hour, aligned to Open-Meteo) | Orchestrator: dispatches `fetch_forecast_for_spot` per spot with 2s staggered countdown to avoid API bursting |
| `analyze_historical_data_gaps()` | 2x/day (0:45, 12:45 UTC, Celery Beat) | Find sessions missing weather, queue fetch tasks |
| `fetch_historical_conditions_date_range(spot_id, start, end)` | Queued by gap analysis | StormGlass historical fetch, 3 retries, 15min delay |
| `extract_tide_for_spot(spot_id)` | post_save signal on SurfSpot / management command | Extract FES2022b harmonic constants, save to TideConstituent |
| `update_tide_predictions()` | Daily 2:00 UTC (Celery Beat) | Orchestrator: dispatches `compute_tide_for_spot` per spot with 1s stagger |
| `compute_tide_for_spot(spot_id, days=8)` | Dispatched by orchestrator | Predict tide heights from stored constants, bulk upsert to TidePrediction |
| `backfill_tide_predictions()` | Daily 2:15 UTC (Celery Beat) | Compute historical tide data for session/check dates missing predictions |
| `compute_tide_for_date(spot_id, date)` | On-demand / dispatched / post_save signal | Predict 1-day tide heights for a specific date, idempotent |
| `cleanup_old_tide_predictions()` | Daily 2:30 UTC (Celery Beat) | Delete old TidePrediction rows, preserving session/check dates |

### Surf Tasks (`surf/tasks.py`)
| Task | Trigger | Description |
|------|---------|-------------|
| `update_spot_session_stats()` | 2x/day (0:30, 12:30 UTC, Celery Beat) | Recalculate session condition stats (avg + true min/max) for all spots, writes to `SurfSpotSessionStats` |
| `update_spot_session_stats_single(spot_id)` | On-demand | Same for single spot |
| `derive_all_preferences()` | Daily (1:00 UTC, Celery Beat) | Re-derive P25-P75 preference ranges for opted-in spots |
| `derive_all_weights()` | Daily (1:15 UTC, Celery Beat) | Update scoring weights for opted-in spots (currently writes defaults) |

### User Tasks (`users/tasks.py`)
| Task | Trigger | Description |
|------|---------|-------------|
| `send_user_notification(user_id, type, data)` | On-demand | Notification dispatcher (skeleton) |
| `process_user_analytics(user_id)` | Manual | User behavior analysis (partial implementation) |
| `cleanup_inactive_users()` | Manual | Log users inactive for 1+ year |

### Periodic Task Registration
- Management command: `python manage.py setup_periodic_tasks`
- Stored in PostgreSQL via django-celery-beat
- Managed via Django Admin: `/admin/django_celery_beat/periodictask/`

### Management Commands
| Command | Description |
|---------|-------------|
| `setup_periodic_tasks` | Initialize default Celery Beat schedules |
| `merge_spots <source_id> <target_id> [--apply] [--keep-weather]` | Merge duplicate spots. Moves sessions, preferences (skips conflicts), deletes stats. Weather deleted by default, `--keep-weather` migrates unique records. Aborts if spots >250m apart. Dry-run without `--apply`. Atomic transaction. |
| `extract_tide_constituents [--all] [--spot-id ID]` | Dispatch tide constituent extraction tasks. Default: spots missing constituents. `--all`: force re-extract all. `--spot-id`: single spot. |

---

## 9. Django Admin

### SurfSpot Admin
- `list_display`: name, country, latitude, longitude, visibility, last_forecast_update, created_at
- `list_filter`: visibility, created_by, break_type, country
- `search_fields`: name, description
- Bulk actions: `make_public`, `make_private`

### SurfSession Admin
- `list_display`: user, surfspot, datetime, crowd_rating, surf_condition_rating, personal_rating
- `list_filter`: user, surfspot, ratings, datetime
- `search_fields`: user email, spot name, comment
- `date_hierarchy`: datetime

### SurfSpotCheck Admin
- `list_display`: user, surfspot, datetime, surf_condition_rating, crowd_rating, wave_size
- `list_filter`: user, surfspot, wave_size
- `search_fields`: user email, spot name, comment
- `date_hierarchy`: datetime

---

## 10. Views & URL Structure

### Root URLs
- `/health/` - Health check (JSON)
- `/admin/` - Django admin
- `/accounts/` - Auth (login, signup, settings, email verification, password reset)
- `/about/`, `/imprint/`, `/privacy/` - Static pages

### Navigation
4-item nav: Home / Spots / Map / Plan. Desktop: inline pill tabs in top bar (sm: breakpoint, 640px+). Mobile: fixed bottom tab bar with emoji icons + Account (👤) as 5th item (dropdown with Log, Settings, Logout). Active state via `nav_active` context variable set in each view.

### Surf App URLs (`/`)
- `/` - Home (quick-check spot cards + mixed recent activity: sessions + checks)
- `/spots/` - Spot list (filterable)
- `/spots/create/` - Create spot
- `/map/` - Interactive spot map (top-level nav item)
- `/spots/<id>/` - Spot detail. Tabs: Forecast (day pills, today pre-rendered, others lazy-loaded via HTMX), Insights (lazy-loaded via HTMX), Log (lazy-loaded via HTMX)
- `/spots/<id>/tab/insights/` - HTMX endpoint: Insights tab content (spot info, preferences, session stats, charts)
- `/spots/<id>/tab/log/` - HTMX endpoint: Log tab content (sessions, checks, CSV upload)
- `/spots/<id>/forecast/<date>/` - HTMX endpoint: Forecast day content
- `/spots/<id>/edit/` - Edit spot
- `/spots/<id>/delete/` - Delete spot (POST)
- `/spots/<id>/upload/` - CSV upload
- `/spots/<id>/favorite/toggle/` - Toggle spot favorite (HTMX POST)
- `/spots/<id>/log/sessions/` - HTMX endpoint: paginated sessions for log tab (5/page, infinite scroll)
- `/spots/<id>/log/spot-checks/` - HTMX endpoint: paginated checks for log tab (5/page, infinite scroll)
- `/sessions/` - Log / session list (filterable, sortable, paginated 20/page with HTMX infinite scroll)
- `/spot-checks/` - HTMX endpoint: paginated spot checks for session list page (20/page, infinite scroll)
- `/sessions/<id>/` - Session detail + hourly weather
- `/spots/<id>/sessions/create/` - Create session for spot
- `/sessions/<id>/edit/` - Edit session
- `/sessions/<id>/delete/` - Delete session (POST)
- `/sessions/bulk-delete/` - Bulk delete (POST)
- `/plan/` - Plan (placeholder for surf trip planner)

### Data Freshness
- `spot_detail` view checks if forecast data is older than 2 hours
- If stale, triggers async `fetch_forecast_for_spot` Celery task
- View always returns current DB data (doesn't wait for fetch)

### Service Layer (`surf/services/`)

3-layer architecture: Views → Services → Data Access. Services organized by capability:

| Module | Functions | Responsibility |
|--------|-----------|---------------|
| `analytics.py` | `get_session_condition_chart_data`, `derive_spot_preferences`, `get_insights_tab_context` | Chart data (merged sessions + spot checks, rating-bucketed), preference derivation from positive observations |
| `forecast.py` | `serialize_forecast_day`, `ensure_forecast_fresh`, `get_spot_detail_forecast_context`, `get_forecast_day_context` | Forecast serialization, staleness check, Celery dispatch |
| `garmin.py` | `GarminCSVParser`, `process_garmin_csv_upload_for_spot`, `create_session_from_activity_for_spot`, `update_session_tracking_data` | Garmin CSV import pipeline |
| `merge.py` | `find_overlapping_session`, `has_tracking_data`, `merge_sessions`, `try_auto_merge` | Session overlap detection and auto-merge for complementary data |
| `queries.py` | `visible_spots`, `can_view_spot`, `can_edit_spot`, `annotate_favorites`, `get_filtered_spots`, `get_filtered_sessions` | Queryset builders, permissions, filtering/sorting |
| `weather.py` | `get_hourly_weather`, `get_session_detail_context`, `get_check_detail_context` | Hourly weather around session/check datetimes |
| `scoring.py` | `preference_score`, `preference_score_breakdown`, `DEFAULT_WEIGHTS`, `SURFABILITY_GATES`, `TIDE_PHASE_RANGES` | Geometric weighted mean scoring engine — 6 dimension scorers (swell direction/size/period, wind direction/speed, tide), surfability gates, weight normalization |
| `recommendations.py` | `SpotRecommendationService` | Spot recommendation integration (stub — scoring engine built, app integration pending) |

Services never import from `django.http`, `django.forms`, `django.views`, or `django.contrib.messages`. They return dicts or model instances — views decide rendering.

---

## 11. UI Design System

### Design Tokens
Defined in `theme/static_src/src/styles.css` via Tailwind v4 `@theme` directive — single source of truth. Read the file for available semantic colors, text hierarchy, and font tokens. Use semantic tokens (`bg-primary`, `text-danger`) not raw Tailwind colors.

JS chart colors use `chart-colors.js` (`WC.*` global, hardcoded hex). Rating colors are color-blind friendly (purple-grey-green).

### Component Library
Reusable components in `templates/components/` — read the template files for available variants, sizes, and parameters. Components: `button.html`, `badge.html`, `alert.html`, `delete_modal.html`, `form_field.html`, `spot_info_box.html`, `infinite_scroll_trigger.html`, `hint.html`.

Icons: Heroicons (outline, inline SVG).

---

## 12. Infrastructure

### Docker Services (Development)
| Service | Port | Purpose |
|---------|------|---------|
| surfhub | 8000 | Django dev server |
| db-postgres | 5432 | PostgreSQL 15 |
| redis | 6379 | Celery broker + cache |
| celery-worker | - | Background task processing |
| celery-beat | - | Periodic task scheduling |
| flower | 5555 | Task monitoring UI |
| prometheus | 9090 | Metrics collection |
| loki | 3100 | Log aggregation |
| alloy | 12345 | Log shipping |
| grafana | 3000 | Visualization |

### Environment Configuration
- `.envs/.app.dev` - Dev app config (tracked)
- `.envs/.secrets.dev` - Dev secrets — API keys, email (untracked)
- `.envs/.postgres.dev` - Dev DB credentials (tracked)
- `.envs/.app.prod` - Prod app config (untracked, see `.app.prod.example`)
- `.envs/.postgres.prod` - Prod DB credentials (untracked, see `.postgres.prod.example`)

### CI/CD (GitHub Actions)
- Triggered by version tags (`v*`) or manual dispatch
- Test job: PostgreSQL 16 + Redis 7 services, pytest (excluding integration), ruff format/check, Docker build
- Deploy job: SSH to VPS, pre-deploy validation, Docker Compose up, post-deploy migrations + health check

### Production (VPS)
- **Domain**: https://surfpulse.eu/
- **Reverse proxy**: nginx on ports 80/443
- **App containers** (via docker compose prod): surfhub (8000 internal), celery worker, celery beat, flower (5555), redis (6379)
- Docker managed by sudo user; `dev` user has no Docker access

