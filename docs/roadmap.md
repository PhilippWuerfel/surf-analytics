# Product Roadmap

Last updated: 2026-03-14

## Vision

A personal surf analytics platform that differentiates from typical surf apps by **analyzing and connecting data** to make smart surfspot recommendations. Instead of users manually clicking through spots and comparing conditions, the platform delivers actionable recommendations based on forecast data, session history, and personal preferences.

### Core Data Points
- Surf session data (Garmin/smartwatch tracking, manual entry, ratings)
- Spot check observations (conditions without surfing — "negative data")
- Forecast data (nowcast + 7-day forecast from Open-Meteo)
- Historical conditions (StormGlass API)
- Per-user spot preferences (condition ranges, favorites)

---

## Phase 1: Core Hardening

**Goal**: Make the data pipeline production-reliable and establish test infrastructure for confident iteration.

**Status**: Mostly complete

### Done
- Session frequency bug fixed (`order_by("datetime")`)
- `last_forecast_update` field on SurfSpot for forecast freshness tracking
- Staggered per-spot forecast dispatch (ADR-016)
- Public/private spots with per-user preferences (ADR-015)
- Spot checks with check-to-session conversion (ADR-017)
- Today's forecast interactive visualization — SVG compass, sparklines, time slider (ADR-019)
- 7-day forecast with HTMX day pagination
- Session condition analysis charts (6 Plotly charts on Insights tab)
- Design token system and component library (ADR-018)
- Weather color token centralization (ADR-020)
- Timezone standardization — true UTC storage, spot-local display (ADR-014)
- Self-hosted PostgreSQL migration (ADR-021)

### Remaining
- [ ] **Test coverage (target: 70%+)**
  - `users/tests.py` has 22 tests — expand for auth flows, email verification, user settings
  - Add tests for `surf/services.py` (chart data, preference derivation)
  - Add tests for `weather/services.py` edge cases (API errors, rate limits, null handling)
- [ ] **StormGlass tide data quality** (ADR-007)
  - Historical tide/sea level data is unreliable
  - Evaluate alternatives: free tide APIs (WorldTides, NOAA CO-OPS), or derive tide state from trends
  - Not urgent but must not be forgotten

---

## Phase 2: Smart Recommendations

**Goal**: Replace the stub recommendation service with a session-data-driven scoring engine. Core differentiator — users see today's best spots, best windows, and can plan trips.

**Status**: Experimentation phase (Jupyter notebooks, app integration next)

### Approach: Notebook-First

Validate scoring logic in Jupyter against real data before building into Django.
- `prototypes/analysis/notebooks/20_recommendation_experiments.ipynb` — Centroid + KNN scoring approaches
- `prototypes/analysis/notebooks/21_recommendation_centroid_scoring.ipynb` — Centroid-based actionable recommendations
- `prototypes/analysis/notebooks/22_recommendation_derive_spot_preferences.ipynb` — Preferences derivation from session data
- `prototypes/analysis/notebooks/23_session_data_scoring_potential.ipynb` — Session scoring exploration

See `docs/plans/2026-02-28-recommendation-experiments-design.md` for detailed experiment design.

### Scoring Strategy (Three Layers)

1. **Session-Condition Scoring (~60%)** — primary signal
   - Centroid approach: quality-weighted ideal condition vector per spot from past sessions
   - Quality = favorite(0.4) + session_time(0.2) + total_waves(0.2) + longest_wave(0.2)
   - Score = Gaussian similarity between forecast and centroid
   - Spots with <3 sessions: use SessionStats avg ranges as pseudo-centroid

2. **Spot Preference Scoring (~25%)** — directional alignment
   - `UserSurfSpotPreferences` best_* fields where available, SessionStats ranges as fallback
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
- Home page: replace placeholder sections with scored recommendation cards
- Plan page (`/plan/`): 7-day trip planner with distance tier selector
- Consider `SpotConditionScore` model for pre-computed scores if on-the-fly is too slow

### Future Enhancements
- `spot_facing_direction` field for onshore/offshore wind classification
- KNN approach for data-rich spots (5+ sessions, captures multiple condition sweet spots)
- User ratings integration when data becomes available

### Builds On
- `UserSurfSpotPreferences` range-check helpers (`is_swell_direction_in_range`, etc.)
- `SurfSpotSessionStats` (empirical condition ranges from Celery task)
- `WeatherServiceManager.get_forecast_from_db()` for cached forecast data
- Recommendation experiment notebooks (Centroid, KNN, quality scoring)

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

### Tasks & Views

- Alert evaluation Celery task: runs after `calculate_spot_scores`, checks each active alert
- Email delivery using existing `send_verification_email` pattern
- Alert CRUD views: list, create, edit, delete, history

### Builds On
- `SpotConditionScore` from Phase 2
- `users/tasks.py` notification skeletons (`send_user_notification`, `_send_surf_alert`)

---

## Phase 4: Extended Trip Planning

**Goal**: Extend the forecast-based trip planner (Phase 2) with seasonal patterns and saved trip plans.

Note: Basic 7-day trip planning (forecast-based, distance tiers) is built in Phase 2. This phase adds longer-horizon and saved planning features.

### Scenario: General Planning (any timeframe)

**Use case**: Planning an Atlantic Europe trip — which regions are most promising for a given month?

- Input: Target month(s) or date range, preferred regions/countries
- Process: Use `SeasonalPattern` data to rank spots. Blend with forecast when date range overlaps forecast window.
- Output: Ranked regions/spots with seasonal condition summary, consistency rating

### New Models

- **`SeasonalPattern`** (in `weather/models.py`)
  - `surfspot` (FK), `month` (1-12), avg swell/wind/temp metrics
  - `consistency_score` (0-100), `data_source`
  - Populated from historical `WeatherData` aggregation

- **`TripPlan`** / **`TripPlanSpot`** (in `surf/models.py`)
  - Trip: `user`, `name`, `start_date`, `end_date`, `origin_lat/lng`, `status`
  - TripSpot (M2M through): `trip_plan`, `surfspot`, `priority`, `planned_date`, `score_at_creation`

### Builds On
- Phase 2 scoring engine and `/plan/` page
- Open-Meteo supports up to 16-day forecast (`forecast_days` param)

---

## Phase 5: Mobile & Advanced

**Goal**: Mobile accessibility and ML-powered recommendations.

### Progressive Web App (PWA)
- `manifest.json`, service worker for offline caching
- Cache: home dashboard, recent spot details, alert configs
- Offline: show last-cached recommendations, queue session entries for sync

### ML Recommendation Engine
- Replace Phase 2 rule-based scoring with trained model
- Training data: sessions with ratings as labels, weather conditions as features
- Model: Gradient-boosted trees (XGBoost/LightGBM)
- See `docs/archive/ml-recommendation-plan.md` for detailed 4-phase ML plan

### Native Mobile (if PWA insufficient)
- Django REST Framework / Django Ninja API layer
- Same services, different presentation layer

### TimescaleDB
- Convert `WeatherData` to hypertable for time-series optimization
- Automatic partitioning, compression, faster range queries

---

## Cross-Cutting Concerns

### Region Normalization
`SurfSpot.region` is currently free-text CharField. For trip planner and alerts to work reliably, consider:
- Creating a `Region` model with controlled vocabulary
- Or standardizing existing values + fuzzy matching
- Needed before Phase 3/4 implementation

### Deduplicate Forecast Fetches
- Multiple spots at identical/nearby coordinates trigger separate Open-Meteo API calls
- Acceptable now (Open-Meteo is free, low user count)
- Future: group spots by coordinates before fetching, share result across matching spots

### Django Cache Layer
- Redis is running (Celery broker) but Django cache framework is not configured
- Future: add Redis-backed Django cache for hot data (today's scores, user preferences)

### Monitoring
- Prometheus + Grafana deployed
- Future: custom metrics for forecast freshness, recommendation latency, alert trigger rate, API call counts
