# Product Roadmap

Last updated: 2026-03-04

## Vision

A personal surf analytics platform that differentiates from typical surf apps by **analyzing and connecting data** to make smart surfspot recommendations. Instead of users manually clicking through spots and comparing conditions, the platform delivers actionable recommendations based on forecast data, session history, and personal preferences.

### Core Data Points
- Surf session data (Garmin/smartwatch tracking, manual entry, ratings)
- Forecast data (nowcast + 7-day forecast from Open-Meteo)
- Historical conditions (StormGlass API)
- Personal preferences (region, timeframe, wave/wind conditions, skill level)

---

## Phase 1: Core Hardening

**Goal**: Make the data pipeline production-reliable and establish test infrastructure for confident iteration.

**Status**: Current phase

### Deliverables

- [ ] **Implement `cleanup_old_weather_data` Celery task** (`weather/tasks.py`)
  - Currently a TODO stub returning `deleted_count=0`
  - Deduplication only: for each `(surfspot, source, datetime)` delete older records, keep latest `created_at`
  - No retention policy — all data kept indefinitely for historical analysis
  - Support `dry_run=True` parameter to report duplicate count without deleting
  - Read-time dedup already exists in `get_forecast_from_db()` — this cleans DB bloat
  - Schedule via Beat or run manually as needed

- [ ] **Fix known bugs**
  - `users/tasks.py`: `_calculate_session_frequency` references `.order_by("date")` but model field is `datetime`

- [ ] **Track StormGlass tide data issue**
  - Historical tide data from StormGlass is unreliable
  - Evaluate alternatives: free tide APIs (WorldTides, NOAA CO-OPS), or derive tide state from sea level height trends
  - Not urgent but must not be forgotten

- [ ] **Forecast freshness optimization**
  - Add `last_forecast_update` DateTimeField to `SurfSpot` model
  - Set by `fetch_forecast_for_spot` task on completion
  - Avoids querying all `WeatherData` rows just to check staleness in `spot_detail` view

- [ ] **Test coverage (target: 70%+)**
  - `users/tests.py` is empty - add tests for signup, email verification, user settings
  - Add tests for `surf/services.py` (recommendation service, even though currently a stub)
  - Add tests for `surf/tasks.py` (session metrics calculation)
  - Add tests for `weather/services.py` edge cases (API errors, rate limits, null handling)

### Builds On
- Existing `WeatherData.create_from_*()` bulk_create with `update_conflicts` pattern
- Existing test patterns in `surf/tests.py` and `weather/tests/`

---

## Phase 2: Smart Recommendations

**Goal**: Replace the stub recommendation service with a multi-factor scoring engine. This is the **core differentiator** - users see today's best spots immediately.

### New Models

- **`UserPreference`** (in `users/models.py`)
  - `preferred_regions`, `preferred_countries`, `skill_level` (beginner/intermediate/advanced/expert)
  - `preferred_wave_height_min/max`, `preferred_wind_speed_max`, `preferred_session_times`
  - Populated from an extended user settings page

- **`SpotConditionScore`** (in `surf/models.py`)
  - `surfspot` (FK), `datetime`, `overall_score` (0-100), `swell_score`, `wind_score`, `tide_score`
  - `confidence` (0-1 based on data completeness)
  - Recalculated hourly after forecast refresh

### Prerequisites
- Implement `_analyze_preferred_conditions` in `users/tasks.py` (currently returns hardcoded placeholders) — analyze WeatherData linked to highly-rated sessions to extract user condition preferences

### Scoring Algorithm (in `surf/services.py`)

For each spot with `best_*` preferences, for each forecast hour:
- **Swell score (40%)**: Use existing `is_swell_direction_in_range()`, `is_swell_size_in_range()`. Score 100 if in range, degrade linearly outside. Weight by swell period (longer = better quality).
- **Wind score (30%)**: Use existing `is_wind_direction_in_range()`, `is_wind_speed_in_range()`. Offshore = bonus, onshore = penalty.
- **Tide score (20%)**: Compare `sea_level_height_msl` against `best_tide`/`best_sea_level_*` fields.
- **Secondary factors (10%)**: Cloud cover, temperature, crowd rating from session history.
- **Personalization**: If user has sessions at this spot, bias toward conditions that correlated with high ratings. Use `session_*_avg` fields (already calculated by `update_spot_session_metrics` task).

### Tasks & Views

- New Celery task `calculate_spot_scores` chained after `update_spot_forecasts`
- Update `home` view: replace stub with `SpotConditionScore` query, filter by user preferences
- Update `home.html` template: scored recommendation cards with score badge, key conditions, best time window
- Overlay condition scores on `spot_detail` forecast table (highlight high-score hours)

### Builds On
- `SurfSpot` range-check helpers (`is_swell_direction_in_range`, etc.)
- `SurfSpot.session_*_avg` fields (populated by existing Celery tasks)
- `WeatherServiceManager.get_forecast_from_db()` for condition data
- `recommendation_service` singleton pattern already imported in views

---

## Phase 3: Surf Alerts

**Goal**: Users define condition thresholds for regions/spots and get notified when forecasted conditions match.

### New Models

- **`SurfAlert`** (in `surf/models.py` or new `alerts/` app)
  - `user` (FK), `name`, `is_active`, `spots` (M2M), `regions` (JSON list), `countries` (M2M)
  - Condition thresholds: `min_swell_height`, `max_wind_speed`, `swell_direction_min/max`, `wind_direction_min/max`
  - `min_overall_score` (reuse Phase 2 scoring)
  - `cooldown_hours` (prevent spam), `last_triggered`, `notification_method` (email/in-app/both)

- **`Notification`** (for in-app notifications)
  - `user`, `type`, `title`, `message`, `is_read`, `created_at`
  - Unread count displayed in base template header

### Tasks & Views

- Alert evaluation Celery task: runs after `calculate_spot_scores`, checks each active alert against `SpotConditionScore`
- Wire up existing `_send_surf_alert` skeleton in `users/tasks.py` to real email delivery (pattern from `send_verification_email`)
- Alert CRUD views: list, create, edit, delete, history
- URLs: `alerts/`, `alerts/create/`, `alerts/<id>/edit/`, `alerts/<id>/delete/`

### Builds On
- `users/tasks.py` notification skeletons (`send_user_notification`, `_send_surf_alert`)
- `send_verification_email` in `users/views.py` (working email pattern)
- `SpotConditionScore` from Phase 2

---

## Phase 4: Surf Trip Planner

**Goal**: Enable two trip planning scenarios for Atlantic Europe surf trips.

### Scenario A: Near Future (1-2 weeks)

**Use case**: User is already at the Atlantic coast. Bad conditions in Southern France - should they drive to Asturias, Galicia, or Algarve?

- Input: Current location (or a spot), date range (1-14 days), target regions/countries
- Process: Query `SpotConditionScore` for candidate spots across regions. Rank by best scoring time window. Factor in driving distance (Haversine between coordinates).
- Output: Ranked spot list with score, best day/time window, distance, key condition summary
- Nowcast + 7-14 day forecast drive the recommendation. Seasonal patterns as secondary factor.

### Scenario B: General Planning (any timeframe)

**Use case**: Planning an Atlantic Europe trip - which regions are most promising for a given month?

- Input: Target month(s) or date range, preferred regions/countries, condition preferences
- Process: Use `SeasonalPattern` data to rank spots. Blend with forecast when date range overlaps forecast window.
- Output: Ranked regions/spots with seasonal condition summary, consistency rating, best month

### New Models

- **`SeasonalPattern`** (in `weather/models.py`)
  - `surfspot` (FK), `month` (1-12), `avg_swell_height/period/direction`, `avg_wind_speed/direction`
  - `avg_water_temp`, `avg_air_temp`, `consistency_score` (0-100), `data_source`
  - Populated from historical `WeatherData` aggregation

- **`TripPlan`** / **`TripPlanSpot`** (in `surf/models.py`)
  - Trip: `user`, `name`, `start_date`, `end_date`, `origin_lat/lng`, `status` (draft/active/completed)
  - TripSpot (M2M through): `trip_plan`, `surfspot`, `priority`, `planned_date`, `score_at_creation`

### Tasks & Views

- `populate_seasonal_patterns` Celery task (monthly aggregation of historical weather data)
- Map-based planning UI extending existing Leaflet.js (`spot_map.html` pattern)
- Trip CRUD views: `trips/`, `trips/plan/`, `trips/<id>/`

### Builds On
- `SpotConditionScore` from Phase 2
- `SurfSpot.latitude/longitude` for distance calculation
- `spot_map.html` with Leaflet.js
- Open-Meteo supports up to 16-day forecast (`forecast_days` param)

---

## Phase 5: Mobile & Advanced

**Goal**: Mobile accessibility and ML-powered recommendations.

### Progressive Web App (PWA)
- `manifest.json`, service worker for offline caching
- Cache: home dashboard, recent spot details, alert configs (short TTL for forecast)
- Offline: show last-cached recommendations, queue session entries for sync
- Fastest path to mobile without native development

### ML Recommendation Engine
- Replace Phase 2 rule-based scoring with trained model
- Training data: sessions with ratings as labels, weather conditions as features
- Model: Gradient-boosted trees (XGBoost/LightGBM) for condition-to-rating prediction
- Serving: inference in `calculate_spot_scores` task, results in `SpotConditionScore`
- See `docs/archive/ml-recommendation-plan.md` for detailed 4-phase ML plan

### Native Mobile (if PWA insufficient)
- Django REST Framework / Django Ninja API layer
- Same services, different presentation layer
- API versioning from the start

### TimescaleDB
- Convert `WeatherData` to hypertable for time-series optimization
- Automatic partitioning, compression, faster range queries

---

## Cross-Cutting Concerns

### Region Normalization
`SurfSpot.region` is currently free-text. For trip planner and alerts to work reliably across spots, consider:
- Creating a `Region` model with controlled vocabulary
- Or standardizing existing values + fuzzy matching
- Needed before Phase 3/4 implementation

### API Rate Limiting
- StormGlass has strict rate limits (handled partially with `RateLimitExceededError` + retry logic)
- Trip planner will increase API calls significantly
- Build rate-limit-aware task queue with exponential backoff and daily quota tracking

### Caching
- Redis already running - use Django cache framework with Redis backend
- Cache hot data: today's scores, active alerts, user preferences
- Avoids repeated DB queries for frequently accessed data

### Deduplicate Forecast Fetches
- Multiple users can create spots at identical coordinates — `update_spot_forecasts` fetches once per spot, causing duplicate API calls for same lat/lon
- Acceptable during MVP (Open-Meteo is free, low user count)
- Future: group spots by coordinates before fetching, share result across matching spots

### Monitoring
- Prometheus + Grafana already deployed
- Add custom metrics: forecast freshness, recommendation latency, alert trigger rate, API call counts/quotas
