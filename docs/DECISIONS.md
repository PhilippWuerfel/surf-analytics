# Architecture Decision Records

Log of significant technical decisions. Each entry captures what was decided, why, and what alternatives were considered.

Last updated: 2026-09-01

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
**Status**: Active (updated 2026-03-27)

**Decision**: Store all data in metric units. Convert units only at the display layer through the centralized `surfhub/units.py` helpers defined by ADR-011.

**Rationale**: APIs return metric data. Storing in one system avoids conversion errors and simplifies queries. Imperial is a display concern, not a data concern.

---

## ADR-005: Database-first weather caching

**Date**: 2025
**Status**: Active

**Decision**: Cache all weather data in PostgreSQL via the `WeatherData` model. Views always read from DB, never call APIs directly.

**Rationale**: Decouples the user experience from API availability and latency. Users get instant page loads from cached data. Background Celery tasks handle the slow API fetching asynchronously.

**Trade-off**: Data can be up to 2 hours old. Acceptable for surf forecast use case where conditions don't change minute-to-minute.

---

## ADR-006: Business logic in services.py

**Date**: 2025
**Status**: Superseded by ADR-024

**Decision**: Keep business logic in dedicated `services.py` files per app. Views are thin (validate input, call service, return response). Models handle data structure and validation only.

**Rationale**: Separates concerns cleanly. Services can be reused by views, Celery tasks, and future API endpoints without duplication. Makes testing easier (mock the service, test the logic).

---

## ADR-007: StormGlass historical tide data quality

**Date**: 2026-02-28
**Status**: Resolved by ADR-027

**Decision**: Acknowledged that StormGlass historical tide/sea level data is unreliable. Tracking for future resolution.

**Problem**: Historical data fetched from StormGlass has inaccurate tide information. The `sea_level` field from StormGlass is mapped to both `WeatherData.sea_level` and `WeatherData.sea_level_height_msl`, which may represent different datums (chart datum vs mean sea level).

**Resolution**: ADR-027 introduced offline tide predictions via pyTMD + FES2022b, replacing API-sourced sea level data with harmonic-model predictions at 10-minute resolution.

---

## ADR-008: uv as package manager

**Date**: 2025
**Status**: Active

**Decision**: Use uv instead of pip/poetry for Python dependency management.

**Rationale**: Significantly faster than pip (10-100x), handles virtual environments natively, supports `pyproject.toml` as the single config file. Each service maintains its own `.venv` managed by uv.

---

## ADR-009: Celery Beat with database scheduler

**Date**: 2025
**Status**: Active

**Decision**: Use django-celery-beat with `DatabaseScheduler` for periodic tasks instead of file-based or static schedules.

**Rationale**: Schedules are stored in PostgreSQL, manageable via Django Admin. Tasks can be added, modified, or disabled without code deployment.

---

## ADR-011: Centralized unit conversion utility

**Date**: 2026-03-04
**Status**: Active (updated 2026-03-27)

**Decision**: Create `surfhub/units.py` as the single source of truth for unit type detection, label generation, and conversion. All models use it — no per-model hardcoded conversion logic.

**Rationale**: Originally `SurfSpot.get_as_imperial()` and `WeatherData.get_as_imperial()` had duplicated conversion logic. The utility maps field name substrings to unit types (e.g., "swell_size" → "length" → m→ft), keeping conversion logic in one place.

**Update (2026-03-27)**: Completed migration — `WeatherData.get_as_imperial()` and `WeatherData.get_units()` hardcoded methods removed. All models now delegate to centralized utility. Added wind speed unit override support (`wind_speed_unit` parameter) for per-user wind unit preference (km/h, mph, m/s, knots).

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
- **Data layer**: `serialize_forecast_day()` in `surf/services/forecast.py` serializes hourly WeatherData + user preferences + sun times. Alpine.js `$watch('sliderHour')` triggers reactive updates across all three visualizations.

**Rationale**: The previous layout was a wall of raw numbers requiring mental parsing. Direction values in degrees are meaningless without a compass. The time slider lets users scrub through the day's forecast intuitively, and sparklines show trends at a glance. Removing the per-spot Leaflet map reduces page weight (the map is already available on the Map nav page and Insights tab).

**Alternatives considered**:
- Plotly scatterpolar for compass: Evaluated alongside SVG. SVG chosen for smaller bundle, faster updates, and full styling control
- Chart.js / Plotly for sparklines: Overkill for simple line + area charts. Raw SVG with Catmull-Rom smoothing is ~50 lines
- Keep Leaflet map on Today tab: Redundant with Map page and Insights tab

**File**: `theme/static_src/js/conditions-viz.js` (~550 lines, Alpine.js component)

---

## ADR-020: Centralized chart color tokens

**Date**: 2026-03-13 (updated 2026-03-16)
**Status**: Active

**Decision**: Define chart colors (weather + rating) in two parallel sources: CSS custom properties in `styles.css` @theme for template classes, and `chart-colors.js` (WC global, renamed from `weather-colors.js`) with hardcoded hex values for JS visualizations. Weather best-range colors are variable-specific (blue tint for swell, teal tint for wind). Rating bucket colors use a color-blind friendly purple-grey-green palette.

**Rationale**: Colors were scattered across 3 JS files and templates with two conflicting schemes. CSS tokens serve templates, JS helper serves visualizations. Hex values hardcoded in JS because Tailwind v4 compiles to oklch format which requires complex parsing. Rating colors were added to the same system when Insights charts were redesigned (ADR-025) — same dual-source pattern avoids a third color definition location.

**Alternatives considered**:
- JS-only module: Templates can't import it, creates two sources of truth
- Keep red for swell: Goes against surf/meteo industry convention (blue = water/ocean)
- Single red for all best ranges: Ambiguous in mixed plots (which range is swell vs wind?)
- Separate `rating-colors.js`: Unnecessary fragmentation when `WC` already serves as the global color namespace

---

## ADR-021: Self-hosted PostgreSQL over Supabase

**Date**: 2026-03
**Status**: Active

**Decision**: Migrate from Supabase-hosted PostgreSQL to a self-hosted PostgreSQL 15 container in Docker Compose on the VPS.

**Rationale**: Lower latency (Docker network vs internet round-trip), no external dependency or connection limits, no ongoing cost, simpler architecture with everything co-located on one machine.

**Alternatives considered**:
- Stay on Supabase: Works but adds latency, cost, and an external dependency for a single-user app
- Managed PostgreSQL (e.g. DigitalOcean): Overkill for a personal project already running on a VPS

---

## ADR-022: Spot detail HTMX lazy-loaded tabs

**Date**: 2026-03-14
**Status**: Active

**Decision**: Lazy-load Insights and Log tabs on spot detail page via HTMX. Only Forecast tab content loads on initial page load. Insights and Log tabs fetch their content from dedicated endpoints (`/spots/<id>/tab/insights/`, `/spots/<id>/tab/log/`) when first clicked. CDN scripts (Leaflet, Plotly) always load in `<head>` (browser-cached). Tab state managed by Alpine.js with `data-loaded` guard to prevent re-fetching.

**Rationale**: Spot detail loaded Plotly charts, Leaflet map, session stats, and session/check queries even when user only viewed the forecast. Lazy-loading cuts initial payload significantly — most visits only need forecast data.

**Alternatives considered**:
- Load everything eagerly: Slow initial page load, wasted DB queries and bandwidth
- Conditional CDN loading: Adds complexity, minimal savings since CDNs are browser-cached after first load
- Declarative `hx-trigger="click"` on tabs: Less control over loading state; `htmx.ajax()` with `data-loaded` guard gives precise one-time fetch behavior

---

## ADR-023: Session list HTMX pagination

**Date**: 2026-03-14
**Status**: Active

**Decision**: Paginate all session and spot check lists with HTMX infinite scroll. Sentinel `<div>` with `hx-trigger="intersect root:#container-id"` auto-fetches next page when scrolled into view. Scroll containers use viewport-relative max-heights (`max-h-[50vh]`, `max-h-[30vh]`) so all page sections remain accessible. Four separate row partials (session list, check list, log sessions, log checks) — no shared template, since contexts differ significantly (checkboxes vs ratings, UTC vs local tz). Page sizes: 20 for session/check list pages, 5 for log tab.

**Rationale**: All 300+ sessions rendered at once, page grew infinitely. Fixed-height scroll containers with infinite scroll keep the page layout stable. `hx-trigger="intersect root:#id"` scopes IntersectionObserver to the scroll container (not viewport), preventing cascading fetches.

**Alternatives considered**:
- `hx-trigger="revealed"`: Uses viewport as IntersectionObserver root — fires immediately for elements inside overflow containers, causing infinite fetch cascades
- Traditional page navigation (prev/next links): Worse UX — user loses scroll position
- Shared row template with conditionals: Too many context differences between session list, log tab, and check list

---

## ADR-024: Service layer as capability-based package

**Date**: 2026-03-14
**Status**: Active (supersedes ADR-006)

**Decision**: Split monolithic `services.py` into a `services/` package organized by capability: `forecast.py`, `analytics.py`, `queries.py`, `weather.py`, `recommendations.py`. Services decouple from Django HTTP (never import `django.http`, `django.forms`, `django.views`, `django.contrib.messages`) but use Django ORM freely. Views pass `form.cleaned_data` to services, never Form objects.

**Rationale**: 3-layer architecture (Views → Services → Data Access) following Sentry / HackSoft Django Styleguide patterns. Decoupling from HTTP (not ORM) is the practical professional consensus — wrapping ORM in pure Python adds boilerplate without enabling a realistic migration path. Capability-based organization (what question does this answer?) makes services reusable across views. Views stay organized by URL/resource.

**Alternatives considered**:
- Entity-based services (spot_service.py, session_service.py): Creates god-objects that grow unbounded as features cross entities
- Full ORM decoupling (repository pattern): Adds abstraction layer with no realistic migration benefit for a Django monolith
- Split views by capability too: Views are composition points (spot_detail calls forecast + analytics + queries) — splitting them fragments the HTTP layer unnecessarily

---

## ADR-025: Rating-colored unified Insights charts

**Date**: 2026-03-16
**Status**: Active

**Decision**: Merge sessions and spot checks into unified Insights charts colored by rating bucket instead of by source type. Use a color-blind friendly purple-grey-green palette. Apply the same rating-bucketed stacking to histograms and polar charts. Scatter plots retain source type distinction (circle vs diamond markers) but use rating colors for fills.

**Rating buckets**: favorite (emerald-700 `#047857`), good 4-5 (emerald-500 `#10b981`), neutral 3 (gray-400 `#9ca3af`), poor 1-2 (violet-500 `#8b5cf6`), unrated (blue-500 `#3b82f6`). Favorites override rating — a favorite session always goes into the "favorite" bucket.

**Rationale**: The original chart design separated sessions, favorites, and spot checks into distinct traces (butterfly histograms, step outlines on polar). This created visual complexity without answering the key question: "which conditions produced good vs bad sessions?" Rating-colored stacking directly shows condition quality distribution. Merging sessions + spot checks is valid because both represent observed conditions — the source type distinction matters less than the rating.

Color-blind friendly palette (purple-grey-green) replaces red-amber-green which is indistinguishable for ~8% of users. Unified bar/polar fill colors across swell and wind charts (no more blue vs teal distinction for bars) — only best-range overlays retain the swell=blue / wind=teal convention.

**Key implementation details**:
- `_bin_linear_by_rating()` and `_bin_circular_by_rating()` replace separate bins per source type
- `_collect_log_weather()` uses bulk weather query + binary search (`bisect_left`) instead of N+1 per-entry queries
- Scatter plots include `customdata` for Plotly click-to-navigate (session/check detail)
- Shared HTML legend above all charts (not per-chart Plotly legends)
- JS file renamed from `session-charts.js` to `condition-charts.js`

**Alternatives considered**:
- Butterfly histograms (sessions up, spot checks down): Visually complex, hard to compare magnitudes across the zero line
- Separate charts per source type: Doubles chart count, doesn't show the rating story
- Red-amber-green palette: Not accessible for color-blind users
- Per-chart swell/wind color distinction for fills: Unnecessary — rating is the primary dimension, swell/wind is already separated by chart position

## ADR-026: Condition scoring with geometric weighted mean and auto-derive preferences

**Date**: 2026-03-17
**Status**: Active

**Decision**: Score hourly forecast conditions against user preferences using a geometric weighted mean. Each dimension (swell direction, swell size, swell period, wind direction, wind speed) gets a 0-1 sub-score and a user-configurable weight (stored as 0-100 percentages on `UserSurfSpotPreferences`). `DEFAULT_WEIGHTS` in `scoring.py` is the single source of truth for weight defaults. Model fields use static literals matching these defaults but are not the canonical source.

User preferences support three interaction modes:
1. **Auto-suggest**: `derive_spot_preferences()` calculates P25-P75 ranges from positive session weather data, populates the edit form in-memory as a suggestion (not persisted until user saves)
2. **Auto-derive (flags ON)**: Inputs disabled in UI. On save, server writes derived ranges / default weights server-side, ignoring missing POST data from disabled inputs. Celery tasks (`derive_all_preferences`, `derive_all_weights`) periodically refresh opted-in preferences
3. **Manual (flags OFF)**: User edits freely, values read from POST on save

**Rationale**: Geometric mean naturally handles dimensions where any single bad score (e.g. onshore wind) should tank the overall rating, unlike arithmetic mean which averages it away. Server-side reset on auto-derive save solves the HTML `disabled` inputs not POSTing — the server doesn't rely on form data when auto-derive is ON.

**Alternatives considered**:
- Arithmetic weighted mean: Over-rewards mediocre conditions, doesn't penalize one bad dimension enough
- Remove disabled inputs entirely: Loses the UX signal that fields are system-managed
- Client-side hidden inputs for disabled fields: Fragile, duplicates state between visible and hidden inputs

## ADR-027: Offline tide predictions via pyTMD + FES2022b

**Date**: 2026-03-17
**Status**: Active (resolves ADR-007 for tide data)

**Decision**: Use pyTMD harmonic model with FES2022b tidal constituent data for tide predictions instead of API-sourced sea level data. Two-phase architecture: (1) one-time extraction of harmonic constants per spot from FES2022b netCDF files, (2) daily prediction from stored constants using pure math.

**Rationale**: API sea level data had two failure modes — hourly resolution missed actual extremes (high tide at 14:23 lost between 14:00 and 15:00), and StormGlass historical `seaLevel` returned near-constant values (ADR-007). Offline harmonic prediction solves both: 10-minute resolution captures exact extreme times, and predictions are pure math with no API dependency.

Memory-safe on 4GB VPS: extraction loads each of 34 FES2022b files individually with geographic subsetting (1.4 MB peak), prediction is pure trig from stored constants (0.4 MB, 0.07s per spot). Worker container has 512M memory limit.

**Key design choices**:
- `TideConstituent` as separate OneToOne model (not JSONField on SurfSpot) — SurfSpot queried with all fields in 18+ places, 2.2KB JSON per spot would bloat every query
- `TidePrediction` model with 10-min resolution (~144 rows/day/spot) — enables smooth frontend curves and precise extreme times
- `post_save` signal on SurfSpot triggers extraction on create or coordinate change
- FES2022b data mounted read-only into worker container only

**Alternatives considered**:
- WorldTides / NOAA CO-OPS APIs: External dependency, rate limits, doesn't cover all Atlantic spots
- pyTMD's built-in `compute.tide_elevations()`: Loads all 34 global grids simultaneously → OOM on 4GB VPS
- Store tide data on SurfSpot model: Bloats every SurfSpot query with 2.2KB of harmonic constants

## ADR-028: Exclude tide from auto-derive preferences

**Date**: 2026-03-23
**Status**: Active

**Decision**: Remove tide phase and sea level height from `derive_spot_preferences()`. Users set `best_tide` manually. Tide scoring and Insights visualizations remain unchanged.

**Rationale**: The P25-P75 percentile approach used for swell/wind derivation is statistically invalid for tide. Tide phase at session time is near-uniformly distributed — surfers go when their schedule allows, not based on tide. Analysis (NB25) confirmed: KS tests cannot reject uniformity for any spot with sufficient data, P25-P75 always converges to "mid", and small samples produce noise. Unlike swell direction (which varies day-to-day and users self-select for), the ~12.5h tide cycle means session timing relative to tide is essentially random. Additionally, 90%+ of sessions are unrated, so there is no signal to discriminate good vs bad tide conditions.

**Alternatives considered**:
- KS uniformity gate before deriving: Only derive when p < 0.05. Theoretically sound but requires rated data that doesn't exist yet
- Spot-level `best_tide` as fallback: Use `SurfSpot.best_tide` as default for user preferences. Viable future enhancement but orthogonal to the derivation problem

## ADR-029: Pydantic models + type hints for service layer

**Date**: 2026-03-23
**Status**: Active (updated 2026-09-01)

**Decision**: Use Pydantic v2 models for structured DTO-style service outputs that cross boundaries, especially JSON/frontend payloads and multi-field computed results. Do not wrap simple Django model/queryset returns or template context dicts just for the sake of using Pydantic. Keep one `schemas.py` per app when schemas are needed (`surf/schemas.py`, `weather/schemas.py`). Type hints on all function signatures. mypy available via `make typecheck` (not yet in `make check`).

**Key models**: `ForecastDay`, `ForecastHour`, `PreferenceRange`, `ScoreBreakdown` (surf); `TidePoint`, `TideExtreme`, `TidalInfo`, `WeatherRow` (weather).

**Rationale**: Service functions returned untyped dicts everywhere — forecast data, chart data, scoring results. This made it hard to reason about data shapes flowing between services, views, and JS. Pydantic adds runtime validation and IDE support. Early-stage is the best time — no migration burden.

**Conventions**:
- Use Pydantic for DTO-style payloads such as forecast visualization data, tide points/extremes, and scoring breakdowns
- Callers use `.model_dump()` for JSON serialization when a Pydantic payload is rendered into frontend data
- `_context` service helpers may return plain dicts for `render()` contexts
- Query helpers may return Django QuerySets or model instances when that is the natural shape
- Django Forms remain the request-validation layer; Django models remain the persistence/domain-record layer
- Celery tasks may return plain dicts for fire-and-forget task metadata
- `frozen=True` is appropriate for immutable data snapshots

## ADR-030: Explicit `has_tracking_import` flag for tracking data detection

**Date**: 2026-04-04
**Status**: Active

**Decision**: Use an explicit boolean `has_tracking_import` on `SurfSession` to detect whether a session has smartwatch data, instead of inferring from field values (`elapsed_time`, `distance`). The flag is set at the three import entry points: session creation from CSV, session update from CSV, and merge absorption.

**Rationale**: The session form exposes `elapsed_time` as "Session duration" — users can manually enter it. Inferring tracking status from `elapsed_time is not None` caused false positives that blocked auto-merge. The app knows exactly when tracking data is imported (only in `garmin.py`), so recording that fact explicitly is more robust than field-sniffing.

**Alternatives considered**:
- Check `distance` only (never in form): Works today but breaks if `distance` is ever added to the form
- `source` enum field (`manual`, `csv_import`, `merged`): Semantics become unclear after merge — does a merged session have source "manual" or "csv_import"? The flag answers the right question: "has this session received device data?"

## ADR-031: Auto-merge decoupled from CSV update checkbox

**Date**: 2026-04-04
**Status**: Active

**Decision**: Session auto-merge (combining a manual session with tracking data) always happens automatically during CSV upload, regardless of the "Update existing sessions" checkbox. The checkbox only controls whether previously imported sessions are overwritten with newer CSV data.

**Rationale**: Merge is always safe — it only fills empty fields and never overwrites existing values. Gating merge behind the checkbox was a UX problem: users had to understand a technical distinction between "merge" and "update" to get expected behavior. Separating the concerns makes the upload flow intuitive.

## ADR-032: Production security posture — fail-loud secrets, SSL/HSTS policy

**Date**: 2026-06-14
**Status**: Active

**Decision**: Production must refuse to boot on misconfiguration rather than fall back to insecure defaults, and HTTPS/HSTS is enforced at both the Django and nginx layers.

- `SECRET_KEY` has **no default** in `base.py`. Production (`production.py`) raises `ImproperlyConfigured` if it is unset; development and testing supply an explicit `*-insecure-key-not-for-prod` fallback so local/CI runs work without configuration.
- Boolean environment flags are parsed via a tolerant `_envbool()` helper (accepts `1/true/yes/on`) instead of `int(...)`, which crashed on the intuitive `DEBUG=true`.
- Secure-by-default production flags: `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` all default to `True`.
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` is set so Django sees TLS through the nginx reverse proxy and emits HSTS. `SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD` are enabled; nginx also sends `Strict-Transport-Security` on both vhosts.
- Dropped the deprecated `SECURE_BROWSER_XSS_FILTER` (the `X-XSS-Protection` header is ignored/harmful in modern browsers).
- Minimum password length raised from Django's default 8 to 12.

**Rationale**: The previous `SECRET_KEY = os.environ.get("SECRET_KEY", "fabulous secret")` default was inherited by production, so a missing env var would silently sign sessions/tokens with a public key. Failing loud surfaces misconfiguration at deploy time instead of shipping a forgeable key. SSL/HSTS was effectively disabled because the proxy header was commented out, so Django never considered requests secure. Trusting `X-Forwarded-Proto` is safe here: clients cannot reach Django directly — nginx is the only ingress.

**Alternatives considered**:
- *Keep an insecure default and rely on deploy discipline*: rejected — the whole class of "forgot to set the key" failures stays silent.
- *Enforce HTTPS only at nginx*: rejected — defense-in-depth is cheap, and Django-layer secure-cookie/redirect behavior depends on `request.is_secure()` being correct.

## ADR-033: Optional Sentry error reporting instead of self-hosted observability

**Date**: 2026-09-03
**Status**: Active

**Decision**: Remove the unused development-only Prometheus, Loki, Grafana,
and Alloy stack, including Django Prometheus instrumentation and the public
`/metrics` route. Use optional server-side Sentry error reporting in production,
enabled only when `SENTRY_DSN` is configured. Default PII collection,
request-body and application-log capture, performance tracing, profiling, and
replay remain disabled.

**Rationale**: This is a small, single-application deployment. The self-hosted
stack added four services, collected logs from every Docker container on the
host, and was not deployed or used in production. Sentry covers the current
need for unhandled Django and Celery exception reporting with substantially less operating
overhead. Docker logs and `/health/` remain available for local diagnosis and
deployment checks.

**Alternatives considered**:
- *Keep the stack behind a Compose profile*: rejected because there is no active user or operational requirement for it.
- *Keep `/metrics` for a future scraper*: rejected because an unauthenticated production endpoint and instrumentation overhead should not be retained speculatively.
- *Enable Sentry tracing and PII collection*: rejected until a concrete diagnostic need and privacy review justify the additional data processing.
