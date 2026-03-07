# Product Roadmap

Last updated: 2026-03-05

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

**Goal**: Replace the stub recommendation service with a session-data-driven scoring engine. Core differentiator -- users see today's best spots, best windows, and can plan trips.

**Status**: Experimentation phase (Jupyter notebooks first, app integration second)

### Approach: Notebook-First

Validate scoring logic in Jupyter against real data before building into Django.
- `prototypes/analysis/notebooks/20_recommendation_experiments.ipynb` — Centroid + KNN scoring approaches (completed)
- `prototypes/analysis/notebooks/21_recommendation_centroid_scoring.ipynb` — Centroid-based actionable recommendations: today/3-day/7-day (current)

### Data Reality (as of 2026-03-05, USER_ID=1)

- 63 spots, 296 sessions, 336K weather data points
- **best_* preferences sparse**: 12/63 spots have swell/wind direction, 1 has size, 0 have speed
- **SurfSpotSessionStats rich**: 71 spots have empirical condition ranges from actual sessions
- **Garmin metrics = quality signal**: session_time(281), total_waves(295), longest_wave(295), favorite(40)
- **No user ratings** (personal/condition/crowd all 0) -- quality derived from Garmin data only

### Scoring Strategy (Three Layers)

1. **Session-Condition Scoring (~60%)** — primary signal
   - Centroid approach: quality-weighted ideal condition vector per spot from past sessions
   - Quality = favorite(0.4) + session_time(0.2) + total_waves(0.2) + longest_wave(0.2)
   - Score = Gaussian similarity between forecast and centroid
   - Spots with <3 sessions: use SessionStats avg ranges as pseudo-centroid

2. **Spot Preference Scoring (~25%)** — directional alignment
   - best_* fields where available (12 spots), SessionStats ranges as fallback (71 spots)
   - Direction in-range with Gaussian decay, size/speed with linear decay

3. **General Condition Quality (~15%)** — surfability baseline
   - Swell period bonus (longer = better), wind speed penalty (lighter = cleaner)
   - Minimum swell height threshold (too small = not surfable)

### Three Use Cases

1. **Today**: Best spots within driving distance, ranked by current/remaining-hours score
2. **3-Day Windows**: Best consecutive-hour windows across spots for next 3 days
3. **7-Day Trip Planner**: Day-by-day itinerary per distance tier (1h / 3-5h / >5h drive)

Distance: Haversine + ~50km/h coastal road heuristic. User provides origin coordinates.

### App Integration (after notebook validation)

- `SpotRecommendationService` in `surf/services.py` — replace stub with validated scoring logic
- Celery task `calculate_spot_scores` chained after `update_spot_forecasts` (hourly)
- Home page: replace 3 placeholder sections with scored recommendation cards
- Plan page (`/plan/`): 7-day trip planner with distance tier selector
- Consider `SpotConditionScore` model for pre-computed scores if on-the-fly is too slow

### Future Enhancements
- `spot_facing_direction` field for onshore/offshore wind classification (see notebook 20, Section 11)
- KNN approach for data-rich spots (5+ sessions, captures multiple condition sweet spots)
- User ratings integration when data becomes available
- `UserPreference` model for explicit preference capture

### Builds On
- `SurfSpotSessionStats` (empirical condition ranges from Celery task)
- `SurfSpot` range-check helpers (`is_swell_direction_in_range`, etc.)
- `WeatherServiceManager.get_forecast_from_db()` for cached forecast data
- `recommendation_service` singleton pattern already imported in views
- Notebook 20 experiments (Centroid, KNN, quality scoring, feature engineering)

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

## Phase 4: Extended Trip Planning

**Goal**: Extend the forecast-based trip planner (Phase 2) with seasonal patterns and saved trip plans.

Note: Basic 7-day trip planning (forecast-based, distance tiers) is built in Phase 2. This phase adds longer-horizon and saved planning features.

### Scenario: General Planning (any timeframe)

**Use case**: Planning an Atlantic Europe trip -- which regions are most promising for a given month?

- Input: Target month(s) or date range, preferred regions/countries
- Process: Use `SeasonalPattern` data to rank spots. Blend with forecast when date range overlaps forecast window.
- Output: Ranked regions/spots with seasonal condition summary, consistency rating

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
- Saved trip CRUD: `trips/`, `trips/<id>/`

### Builds On
- Phase 2 scoring engine and `/plan/` page
- `SurfSpot.latitude/longitude` for distance calculation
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
