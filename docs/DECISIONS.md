# Architecture Decision Records

Log of significant technical decisions. Each entry captures what was decided, why, and what alternatives were considered.

Last updated: 2026-03-13

---

## ADR-001: Email-based authentication over username

**Date**: Project inception
**Status**: Active

**Decision**: Use email as the primary identifier (`USERNAME_FIELD = "email"`) instead of Django's default username.

**Rationale**: Email is the natural identifier for this app. Users don't need public profiles or display names. Email also serves as the communication channel for verification and future alerts.

**Alternatives considered**:
- Django default username + email: Adds unnecessary field, users would forget usernames
- Social auth (OAuth): Over-engineering for a personal tool

---

## ADR-002: HTMX + Alpine.js + Tailwind CSS over SPA framework

**Date**: Project inception
**Status**: Active

**Decision**: Use server-rendered Django templates with HTMX for partial updates, Alpine.js for client-side state, and Tailwind CSS for styling.

**Rationale**: This stack keeps the architecture simple (one language, one deployment), avoids the complexity of a separate frontend build/deploy pipeline, and is fast to iterate on. Django templates with HTMX handle 95% of interactivity needs for this app (form submissions, partial page updates, filtering).

**Alternatives considered**:
- React + Django REST Framework: Much more complex, separate frontend deployment, overkill for server-driven UI. Would make sense only if native mobile apps are needed.
- Vue.js / Svelte: Same drawbacks as React, slightly simpler but still a separate build pipeline.
- Next.js: Would require moving entirely out of Django ecosystem.

**Future note**: If cross-platform mobile apps are needed, add an API layer (DRF/Django Ninja) alongside the existing Django views. The business logic in `services.py` is already decoupled from views, making this straightforward. PWA is the recommended first step toward mobile.

---

## ADR-003: Open-Meteo as primary forecast API

**Date**: 2025
**Status**: Active

**Decision**: Use Open-Meteo Marine API + Weather API for forecast data. Use StormGlass as secondary for historical data only.

**Rationale**: Open-Meteo is free with no API key required, has good marine data coverage (wave height, swell, wind wave, sea surface temperature), and supports up to 16-day forecasts. This removes cost and rate-limit concerns for the core forecast feature.

**Alternatives considered**:
- StormGlass only: Rate-limited, paid beyond free tier, but has better historical data
- Surfline API: Proprietary, no public API
- NOAA/Copernicus direct: Raw data requires significant processing

**Trade-off**: Open-Meteo doesn't support historical data requests, so StormGlass is still needed for fetching past conditions for sessions. StormGlass historical tide data has known quality issues (see ADR-007).

---

## ADR-004: Metric-first data storage

**Date**: Project inception
**Status**: Active

**Decision**: Store all data in metric units. Convert to imperial only at the display layer via model `get_as_imperial()` methods.

**Rationale**: APIs return metric data. Storing in one system avoids conversion errors and simplifies queries. Imperial is a display concern, not a data concern.

**Implementation**: `CustomUser.preferred_units` drives conversion. Models provide `get_as_imperial()` and `get_units()` classmethods. `WeatherServiceManager.get_forecast_from_db()` accepts `unit_system` parameter.

---

## ADR-005: Database-first weather caching

**Date**: 2025
**Status**: Active

**Decision**: Cache all weather data in PostgreSQL via the `WeatherData` model. Views always read from DB, never call APIs directly.

**Rationale**: Decouples the user experience from API availability and latency. Users get instant page loads from cached data. Background Celery tasks handle the slow API fetching asynchronously.

**Data flow**:
1. Celery Beat triggers `update_spot_forecasts` hourly
2. Task calls Open-Meteo API, saves to `WeatherData`
3. Views call `get_forecast_from_db()` which reads cached data
4. If data is stale (>2h), view triggers an async refresh but still returns current cache

**Trade-off**: Data can be up to 2 hours old. Acceptable for surf forecast use case where conditions don't change minute-to-minute.

---

## ADR-006: Business logic in services.py

**Date**: 2025
**Status**: Active

**Decision**: Keep business logic in dedicated `services.py` files per app. Views are thin (validate input, call service, return response). Models handle data structure and validation only.

**Rationale**: Separates concerns cleanly. Services can be reused by views, Celery tasks, and future API endpoints without duplication. Makes testing easier (mock the service, test the logic).

**Current services**:
- `surf/services.py`: `SpotRecommendationService` (stub, to be replaced with scoring engine)
- `weather/services.py`: `WeatherServiceManager`, `OpenMeteoWeatherService`, `StormGlassService`

---

## ADR-007: StormGlass historical tide data quality

**Date**: 2026-02-28
**Status**: Under investigation

**Decision**: Acknowledged that StormGlass historical tide/sea level data is unreliable. Tracking for future resolution.

**Problem**: Historical data fetched from StormGlass has inaccurate tide information. The `sea_level` field from StormGlass is mapped to both `WeatherData.sea_level` and `WeatherData.sea_level_height_msl`, which may represent different datums (chart datum vs mean sea level).

**Potential solutions**:
- Evaluate free tide APIs (WorldTides, NOAA CO-OPS) as alternatives
- Derive tide state from sea level height trends rather than absolute values
- Add a separate `TideDataService` abstraction

**Impact**: Affects historical session weather display and future tide-based scoring in recommendations.

---

## ADR-008: uv as package manager

**Date**: 2025
**Status**: Active

**Decision**: Use uv instead of pip/poetry for Python dependency management.

**Rationale**: Significantly faster than pip (10-100x), handles virtual environments natively, supports `pyproject.toml` as the single config file. Each service maintains its own `.venv` managed by uv.

**Virtual environment strategy**:
- Root `.venv`: Dev tools (ruff, mypy, pre-commit)
- `services/surfhub/.venv`: All Django service dependencies

---

## ADR-009: Celery Beat with database scheduler

**Date**: 2025
**Status**: Active

**Decision**: Use django-celery-beat with `DatabaseScheduler` for periodic tasks instead of file-based or static schedules.

**Rationale**: Schedules are stored in PostgreSQL, manageable via Django Admin (`/admin/django_celery_beat/periodictask/`). Tasks can be added, modified, or disabled without code deployment.

**Registration**: `python manage.py setup_periodic_tasks` initializes default schedules. Flower (port 5555) provides monitoring UI.

---

## ADR-010: Extract session stats into SurfSpotSessionStats model

**Date**: 2026-03-04
**Status**: Active

**Decision**: Move session-based condition statistics from 10 denormalized fields on `SurfSpot` into a dedicated `SurfSpotSessionStats` OneToOne model. Add true min/max alongside existing average min/max.

**Rationale**: The 10 `session_*_avg` fields on `SurfSpot` only stored averaged per-session extremes, losing the true range of conditions surfed. A separate model keeps `SurfSpot` focused on user-defined preferences while `SurfSpotSessionStats` holds calculated data. The true min/max envelope is valuable for fine-tuning optimal conditions and informing the recommendation algorithm.

**Alternatives considered**:
- Keep fields on SurfSpot and add more: Would bloat SurfSpot further with calculated data mixed alongside user preferences
- Store per-session condition summaries: Too complex for ~3.5 sessions/spot, premature
- Add percentile fields (p10/p90): Deferred — not statistically meaningful with current data volume

**Migration path**: 3-step migration (create model, copy data, remove old fields) with backward-compatible data migration.

---

## ADR-011: Centralized unit conversion utility

**Date**: 2026-03-04
**Status**: Active

**Decision**: Create `surfhub/units.py` as a centralized utility for unit type detection, label generation, and metric-to-imperial conversion. Refactor `SurfSpot` to use it.

**Rationale**: `SurfSpot.get_as_imperial()` and `WeatherData.get_as_imperial()` had duplicated conversion logic. Adding `SurfSpotSessionStats` would have tripled it. The utility maps field name substrings to unit types (e.g., "swell_size" → "length" → m→ft), keeping conversion logic in one place.

**Alternatives considered**:
- Per-model `get_as_imperial()` methods: Current approach, duplicates conversion factors across models
- Mixin class: Would require inheritance changes, less flexible than a utility
- Django field subclass with unit metadata: Over-engineering for the current need

**Scope**: `SurfSpot` refactored to use utility. `WeatherData` left as-is for now (different app, many more field types, separate refactor).

---

## ADR-012: Navigation restructure to Home/Spots/Map/Plan

**Date**: 2026-03-04
**Status**: Active (updated 2026-03-11)

**Decision**: 4-item nav: Home / Spots / Map / Plan. Desktop uses inline pill tabs at sm: breakpoint (640px+). Mobile uses fixed bottom tab bar with a 5th Account item (dropdown with Log, Settings, Logout).

**History**: Originally Home/Spots/Log/Plan. Later, Map was promoted from an in-page toggle on the spots page to a first-class nav item, replacing Log. Log moved to Account dropdown (mobile) and remains accessible via `/sessions/`.

**Rationale**: Map deserves top-level access — it's a primary browsing mode, not a sub-view of spots. Separating list and map into distinct nav items removes the need for an in-page toggle and simplifies each page.

**Alternatives considered**:
- Hamburger menu on mobile: Tested first, but hides navigation behind a tap. Bottom tab bar keeps all items visible.
- md: breakpoint (768px) for desktop nav: Broke at 150% browser zoom. sm: (640px) is more resilient.
- Keep List/Map toggle on spots page: Replaced by promoting Map to nav — simpler, more discoverable.
- "Logbook" vs "Log": "Log" is shorter; now lives in Account dropdown rather than main nav.

## ADR-013: Spot list/map toolbar with auto-submit filters

**Date**: 2026-03-05
**Status**: Active (updated 2026-03-11)

**Decision**: Single compact toolbar card on both spot list and map pages. Filters auto-submit on change via Alpine.js client-side filtering. "+ Add Spot" pill button embedded in the toolbar. Conditional clear link shown only when filters are active. Visibility dropdown includes Favorites filter.

**Rationale**: Reduces UI chrome. Client-side filtering via Alpine.js is instant (no server round-trip). Embedding add button in the toolbar eliminates redundant floating buttons. Same toolbar shared between list and map views via `spot_filter_toolbar.html` include.

**Alternatives considered**:
- Keep explicit Apply button: Required extra tap with no benefit since filters are simple selects.
- FAB (floating action button) for Add Spot: Discarded in favor of inline pill button to reduce visual noise.
- Server-side filtering: Replaced with Alpine.js client-side filtering for instant response.

---

## ADR-014: True UTC storage with spot-local display

**Date**: 2026-03-06
**Status**: Active

**Decision**: Store all timestamps in true UTC in the database. Display times in spot-local timezone (derived from coordinates via TimezoneFinder) on spot detail and session detail pages. Show UTC with timezone label ("8:42 AM UTC") in list views.

**Problem**: Three data sources had inconsistent timezone handling:
- OpenMeteo: API returned local time, stored as-if-UTC (offset of 1-2h for European spots)
- StormGlass: Already correct UTC
- Garmin CSV: Exports local time, parser used `timezone.make_aware(dt)` which assumed UTC

This caused weather timelines to misalign with session times, and session times to be 1-2h off from reality.

**Rationale**: UTC as the single storage standard eliminates ambiguity. Spot-local display (not user-local) is correct for surf context — a session in Guethary at 17:00 CEST should show as 17:00 CEST regardless of where the user is viewing it from. Django's `{% timezone %}` template tag handles DST automatically via `zoneinfo`.

**Alternatives considered**:
- Store in spot-local timezone: Ambiguous during DST transitions, complicates cross-spot queries
- Display in user's browser timezone: Wrong for surf context — session times should reflect the location, not the viewer
- Store timezone name per record: Redundant since it's derivable from spot coordinates

**Implementation**:
- `get_spot_timezone(spot)` utility using TimezoneFinder (lazy singleton, ~40MB shapefile)
- `{% timezone spot_tz %}` blocks in spot_detail.html and session_detail.html
- CSV parser converts Garmin local time to UTC via spot timezone
- Session create/edit views convert form input (spot-local) to UTC on save
- One-time migration commands: `fix_weather_timezone` (328K rows), `fix_session_timezone` (~200 rows)

**Dependencies**: `timezonefinder` and `zoneinfo` (stdlib) added to project.

---

## ADR-015: Public/shared surf spots with per-user preferences

**Date**: 2026-03-11
**Status**: Active

**Decision**: Add `visibility` field to `SurfSpot` (private/public). Extract all condition preference fields (`best_*`) from `SurfSpot` into a new `UserSurfSpotPreferences` model (per-user, per-spot). Make `SurfSpotSessionStats` per-user. Manage preferences exclusively via the Insights tab on spot detail (HTMX inline editing), not on spot create/edit forms.

**Rationale**: Multiple users creating the same spot (e.g., Zurriola) led to redundant weather API calls and no starter set for new users. Public spots solve this. Preferences must be per-user since different surfers have different optimal conditions at the same spot. Moving preference editing to the Insights tab (where the AnglePicker map and session data live) provides better context than the create/edit forms.

**Alternatives considered**:
- Keep preferences on SurfSpot with shared spots: Different users need different preferences at the same spot — doesn't work
- AnglePicker on create/edit forms: Removed — too much UI complexity on forms focused on spot metadata. Insights tab provides better context (map + session data alongside preferences)
- Bidirectional sync (input fields ↔ AnglePicker): Deferred — one-way (map → inputs) is simpler and sufficient

**Key components**:
- `UserSurfSpotPreferences`: all `best_*` fields + helper methods, `unique_together = [user, spot]`
- `SurfSpotSessionStats`: added `user` FK, `unique_together = [spot, user]`
- HTMX preferences partial: display/edit modes, inline save without page reload
- `derive_spot_preferences()`: auto-suggest from session weather data (P10-P90 + tolerance, min 5 sessions)
- `LeafletAnglePicker`: reusable JS class with built-in Leaflet L.Control legend

---

## ADR-016: Staggered per-spot forecast dispatch

**Date**: 2026-03-11
**Status**: Active

**Decision**: Replace synchronous forecast loop in `update_spot_forecasts()` with individual `fetch_forecast_for_spot` tasks dispatched via `apply_async` with 2-second staggered countdown intervals.

**Rationale**: The old approach fetched all spot forecasts in rapid succession within a single task, risking Open-Meteo API rate limiting at scale and providing no per-spot visibility in Flower. Staggered dispatch spreads API load (2s between requests) and gives each spot its own Celery task entry for monitoring and retry.

**Alternatives considered**:
- Synchronous loop with sleep: Blocks the worker for the entire duration, no individual task visibility
- Rate limiter middleware: More complex, doesn't solve the monitoring problem

---

## ADR-017: SurfLogBase abstract model + SurfSpotCheck

**Date**: 2026-03-12
**Status**: Active

**Decision**: Introduce `SurfLogBase` abstract model as shared base for `SurfSession` and new `SurfSpotCheck` model. Each child keeps its own `surfspot` and `user` FK fields (preserving existing `related_name` values). `SurfSpotCheck` captures quick spot observations without a surf session.

**Rationale**: Surfers frequently check spots without surfing. Capturing these observations provides "negative data" (bad conditions observed) valuable for future ML recommendations and enriches spot insights. The abstract base avoids field duplication across models while producing zero SQL changes to the existing `surf_surfsession` table — only a new `surf_surfspotcheck` table is created.

**Alternatives considered**:
- Single model with `is_check` boolean: Simpler but pollutes session data with non-sessions, makes queries awkward, and prevents model-specific fields
- Concrete base table (multi-table inheritance): Adds JOIN overhead on every query and complicates the migration
- No shared base: Would duplicate 6+ field definitions and drift over time

**Trade-off**: Abstract inheritance means no shared DB table for cross-type queries. Mitigated by combining querysets in Python (e.g., home page recent activity merges sessions + checks, sorted by datetime).

---

## ADR-018: Design token system and component library

**Date**: 2026-03-12
**Status**: Active

**Decision**: Establish a design system using Tailwind v4 `@theme` tokens in CSS (not JS config) and Django template includes as reusable components (`button.html`, `badge.html`). Define semantic color tokens (primary, danger, accent, success), text hierarchy tokens (text, text-secondary, text-muted), and font tokens. Use Heroicons (inline SVG) as the standard icon set.

**Rationale**: The frontend had grown organically with inconsistent button styles (10+ variations), duplicated inline `<style>` blocks across 6 auth templates, mixed icon approaches (emoji, inline SVG, text), and hardcoded color values. Before building new features (recommendations, alerts, trip planner), the frontend needed a unified foundation. Django template includes provide a lightweight component system without custom template tags or JS framework overhead.

**Key decisions**:
- Tailwind v4 `@theme` in CSS over v3 JS config: v4's CSS-first approach keeps tokens alongside base styles in one file
- Template includes over custom template tags: Simpler, no Python code, `{% include with %}` handles all current needs
- Heroicons over emoji: Consistent sizing, proper accessibility attributes, works at all display densities
- `form:not(.toolbar)` CSS scoping: Form inputs get `block w-full` by default; filter toolbar forms opt out with `class="toolbar"`
- Alpine.js modals over `confirm()`: Richer UX for destructive actions, consistent pattern across spot/session/check delete

**Alternatives considered**:
- CSS custom properties without Tailwind: Would lose utility-first workflow and require manual class authoring
- Django custom template tags for components: More powerful but heavier — includes cover current needs
- React/Vue component library: Violates the server-rendered architecture decision (ADR-002)
- Icon font (Font Awesome): Larger bundle, less flexible than inline SVG

**Scope**: Phase 1 (tokens + components) and Phase 2 (navigation + action bars) complete. Text color token adoption is incremental — templates switch to `text-text-*` as they're touched in future work.

---

## ADR-019: Today's Forecast interactive visualization (Phase 3)

**Date**: 2026-03-13
**Status**: Active

**Decision**: Replace the Today's Forecast tab content (text grid + Leaflet map + 24 expandable hourly rows) with three interconnected SVG visualizations driven by Alpine.js: a time slider with tide curve, an SVG compass with direction arrows and value labels, and sparkline day overview charts. All data serialized as JSON on page load — no server round-trips on interaction.

**Components**:
- **Time slider**: Draggable sun on a daylight arc shaped by tide (sea_level). Night regions grayed out. Snaps to whole hours. Shows air temp + sea level at selected hour.
- **SVG compass**: Direction arrows for primary swell, secondary swell, and wind. Best-range wedges from user preferences. Multi-line value labels (height/period for swell, speed/gusts for wind) with collision avoidance for close angles.
- **Sparkline day overview**: 6 horizontal sparkline charts (swell height/period, 2nd swell height/period, wind speed, gusts) with best-range highlight bands and cursor-linked value dots.
- **Data layer**: `_serialize_nowcast_json()` in views.py serializes hourly WeatherData + user preferences + sun times. Alpine.js `$watch('sliderHour')` triggers reactive updates across all three visualizations.

**Rationale**: The previous layout was a wall of raw numbers requiring mental parsing. Direction values in degrees are meaningless without a compass. The time slider lets users scrub through the day's forecast intuitively, and sparklines show trends at a glance. Removing the per-spot Leaflet map reduces page weight (the map is already available on the Map nav page and Insights tab).

**Alternatives considered**:
- Plotly scatterpolar for compass: Evaluated alongside SVG. SVG chosen for smaller bundle, faster updates, and full styling control
- Chart.js / Plotly for sparklines: Overkill for simple line + area charts. Raw SVG with Catmull-Rom smoothing is ~50 lines
- Keep Leaflet map on Today tab: Redundant with Map page and Insights tab

**File**: `theme/static/js/forecast-viz.js` (~550 lines, Alpine.js component)

---

## ADR-020: Centralized weather data color tokens

**Date**: 2026-03-13
**Status**: Active

**Decision**: Define weather variable colors in two parallel sources: CSS custom properties in `styles.css` @theme (`--color-swell`, `--color-swell-2nd`, `--color-wind`) for template classes, and `weather-colors.js` (WC global) with hardcoded hex values for JS visualizations. All visualizations reference `WC.*` instead of scattered hex/rgba values. Best-range highlight colors are variable-specific (blue tint for swell, teal tint for wind).

**Color mapping**:
- Swell: blue-600 (`#2563eb`) — industry standard (Surfline, Windy, NOAA use blue for ocean/wave)
- Secondary swell: blue-400 (`#60a5fa`) — same hue, lighter
- Wind/gusts: teal-500 (`#14b8a6`) — distinct from blue, reads as "air"
- Best ranges: variable-colored at low opacity, not a separate color

**Rationale**: Colors were scattered across 3 JS files and templates with two conflicting schemes (forecast-viz: red swell + blue wind; session-charts: blue swell + teal wind). CSS tokens serve templates (`bg-swell`, `text-wind`), JS helper serves visualizations. Hex values are hardcoded in JS rather than read via `getComputedStyle` because Tailwind v4 compiles to oklch format which requires complex parsing. Variable-colored best ranges eliminate ambiguity in mixed plots (polar chart had two red ranges for swell and wind).

**Alternatives considered**:
- JS-only module: Templates can't import it, creates two sources of truth
- Keep red for swell: Goes against surf/meteo industry convention (blue = water/ocean)
- Single red for all best ranges: Ambiguous in mixed plots (which range is swell vs wind?)
