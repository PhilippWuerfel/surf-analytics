# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## Project Overview

Surf analytics platform for tracking surf sessions, analyzing conditions, and providing personalized spot recommendations. Built with Django, PostgreSQL, Celery, and Redis in a containerized microservices architecture.

| Layer | Technology |
|-------|-----------|
| Backend | Django 5.2 + Python 3.12+ |
| Database | PostgreSQL 15 (persistent Docker volumes) |
| Frontend | HTMX + Alpine.js + Tailwind CSS (server-rendered Django templates) |
| Background Tasks | Celery + Redis |
| Scheduler | Django Celery Beat (database-backed) |
| Maps | Leaflet.js + OpenStreetMap |
| Surf Data | Open-Meteo Marine & Weather API (forecast) + StormGlass (historical) + pyTMD/FES2022b (tide predictions) |
| Observability | Prometheus + Loki + Grafana + Alloy |
| Package Manager | uv |
| Deployment | Docker Compose + GitHub Actions CI/CD |

## Goals & Vision

- **Personal surf analytics**: Users track their own sessions, analyze conditions at their spots, and get personalized recommendations. This is NOT a social/sharing platform - users build their own surf knowledge with the right tools.
- **Mobile-friendly web app**: Responsive PWA-ready design. Future cross-platform (iOS/Android) via API layer when needed.
- **ML recommendations**: Personalized spot recommendations based on forecast conditions + user session history (see `docs/archive/ml-recommendation-plan.md`).
- **Data-driven surfing**: Correlate session performance with weather/surf conditions to help users understand what works for them.

## Rules & Constraints

### Communication Style
- Concise and direct response. Sacrifice grammar for the sake of concision.
- No emojis
- Be critical and pragmatic

### Workflow: Plan & Execute

Use the right workflow for the size of the change:

**Small** (bug fix, field addition, template tweak):
- Just do it, run tests

**Medium** (new view, new task, refactor):
- Read `docs/SPEC.md` and `docs/DECISIONS.md` first
- Use Claude Code plan mode (explore, design, get approval, implement)
- No formal spec document needed

**Large** (new feature, new app, architecture change):
1. Read `docs/SPEC.md` and `docs/DECISIONS.md` first
2. Write a spec in `docs/plans/YYYY_MM_DD-<topic>.md`
3. Get explicit approval before writing application code
4. Implement with tests (write tests alongside code, run suite before marking complete)
5. Update `docs/SPEC.md` and `docs/DECISIONS.md` if the change affects system behavior or involved choosing between alternatives

### Plan Mode
- Make the plan concise. Sacrifice grammar for the sake of concision.
- At the end of each plan, give me a list of unresolved questions to answer, if any.

### Documentation

Each doc has a distinct purpose — no duplication across them:

| Doc | Purpose | Contains | Does NOT contain |
|-----|---------|----------|-----------------|
| `CLAUDE.md` | Working reference for development | Commands, conventions, implementation details, current status | Decision rationale or alternatives |
| `docs/SPEC.md` | System behavior specifications | Models, views, data flows, URL structure | Why decisions were made |
| `docs/DECISIONS.md` | Architecture decision log | What was decided, why, alternatives considered | Implementation details (methods, ports, file paths) |
| `docs/plans/` | Design specs for upcoming large features | Detailed design before implementation | Already-implemented features (archive those) |
| `docs/roadmap.md` | Product roadmap (5 phases) | High-level phase descriptions | Implementation details |
| `README.md` | Project overview for external readers | Setup, architecture summary | Internal conventions |

**Maintenance rules**:
- Implementation details (method names, ports, commands) belong in CLAUDE.md/SPEC.md, never in DECISIONS.md — they drift and create conflicts
- ADRs that are fully superseded by a later ADR should be removed (history lives in git)
- Completed plans move to `docs/archive/`
- Comments in code explain _why_, not _what_. Code should be self-documenting
- **Before starting medium/large changes**: Read `CLAUDE.md`, `docs/SPEC.md`, `docs/DECISIONS.md`, and `README.md` to understand current state and flag conflicts
- **After completing medium/large changes**: Update the relevant docs to reflect what changed. Add a new ADR in `DECISIONS.md` if an architectural choice was made
- **Before committing**: Check if the changes warrant doc updates (new models, changed conventions, new patterns). Update docs in the same commit, not as a follow-up

### Code Style
- Python 3.12+, Django 5.2
- Format: `uv run ruff format .` | Lint: `uv run ruff check .` (config in root `pyproject.toml`)
- All data stored in **metric units**; imperial conversion at display layer via centralized `surfhub/units.py` utility and model `get_as_imperial()` methods
- Business logic belongs in `services/` package (by capability), not in views or models
- Views are thin: validate input, call services, return response
- Services never import from `django.http`, `django.forms`, `django.views`, `django.contrib.messages`
- Services can import from `django.db.models`, `django.utils.timezone`, app models, utils
- Views pass `form.cleaned_data` to services, never Form objects
- Pre-commit hooks enforce formatting and linting automatically

### Testing
- Write tests alongside implementation, run the test suite before marking a task complete
- Test files: `tests.py` per app or `tests/` directory with `test_*.py` files
- Mark slow/network-dependent tests with `@pytest.mark.integration`
- Tests run against in-memory SQLite with migrations disabled (see `surfhub/settings/testing.py`)
- CI excludes integration tests: `pytest -m "not integration"`

### Git & Commits
- Commit messages: imperative mood, start with verb (`Add`, `Update`, `Fix`, `Remove`)
- Branch naming: `feature/<description>` or `fix/<description>`
- PRs merge into `main` via GitHub
- Version tags: `v{MAJOR}.{MINOR}.{PATCH}` triggers production deployment

### AI Collaboration
- Read files before modifying them
- Be critical and concise
- Don't add features beyond what's requested
- Don't refactor surrounding code unless asked
- **DRY is a hard rule**: before writing new code, check if an existing function, template, or component already does most of what you need — extend it with a parameter rather than duplicating. When extending something to serve a broader purpose, rename it if the current name no longer reflects its scope
- **Removing or relocating significant UI components (interactive widgets, map integrations, complex JS features) requires explicit confirmation.** A data model change does not imply the associated UI moves. Describe what will be removed and ask before editing.
- Run `uv run ruff format . && uv run ruff check .` from `services/surfhub/` after code changes
- Prefer editing `services/surfhub/` files (the active Django service)
- Never modify migration files manually - use `python manage.py makemigrations`
- Never commit `.env` files or secrets
- Don't add docstrings, comments, or type annotations to code you didn't change

### Frontend
- Stack: **HTMX + Alpine.js + Tailwind CSS v4** with server-rendered Django templates
- Do NOT suggest React, Next.js, Vue, or SPA patterns
- Mobile-first responsive design using Tailwind utility classes
- HTMX for server communication (partial page updates), Alpine.js for client-side state
- Tailwind CSS built via PostCSS (config in `theme/static_src/src/styles.css`)
- **Dev CSS rebuild**: The Docker dev setup mounts `./services/surfhub:/app`, overriding container-built CSS with the local copy — even after `docker compose up --build`. When adding new Tailwind classes (especially arbitrary values like `max-h-[600px]`), either: (1) rebuild CSS locally: `cd services/surfhub/theme/static_src && npm run build` (one-off) or `npm run dev` (watch mode), or (2) `docker compose down && docker compose up -d --build` and temporarily remove the volume mount so the container-built CSS is served

#### Design System (`theme/static_src/src/styles.css`)
- **Design tokens** defined via Tailwind v4 `@theme` directive (not JS config)
- **Colors**: Use semantic tokens (`bg-primary`, `text-danger`, `bg-accent`) not raw Tailwind colors (`bg-blue-600`). Tokens: `primary`, `danger`, `success`, `accent` with `-hover`/`-light` variants
- **Weather colors**: `swell` (blue-600), `swell-2nd` (blue-400), `wind` (teal-500). Use `bg-swell`, `text-wind` etc. in templates. Best ranges are variable-colored (blue for swell, teal for wind).
- **Rating colors**: `rating-favorite` (emerald-700), `rating-good` (emerald-500), `rating-neutral` (gray-400), `rating-poor` (violet-500), `rating-unrated` (blue-500). Color-blind friendly purple-grey-green palette. Use `bg-rating-favorite` etc. in templates.
- **JS chart colors**: `WC.*` global from `chart-colors.js` (loaded in `base.html`). Contains weather colors (`WC.swell`, `WC.wind`, `WC.bestSwellLine`, etc.) and rating colors (`WC.ratingFavorite`, `WC.ratingGood`, etc.). Hex values hardcoded because Tailwind v4 compiles to oklch.
- **Text colors**: `text-text`, `text-text-secondary`, `text-text-muted`, `text-text-placeholder` (adopt incrementally when touching templates)
- **Fonts**: `--font-sans` (Inter + system fallback), `--font-mono` — change in one place
- **Form inputs**: Base styles in `@layer base`. Inputs in `<form>` get `block w-full` automatically. Filter toolbars use `class="toolbar"` on `<form>` to opt out

#### Spacing Conventions

Standard Tailwind classes — no CSS custom properties for spacing.

**Page-level spacing is centralized in `base.html`'s `<main>` element:**
- Horizontal: `px-4 sm:px-6 lg:px-8` — always from base, never in page templates
- Vertical: `{% block main_class %}py-4{% endblock %}` — default `py-4`, pages override via block

| Page type | `main_class` override | Vertical padding |
|-----------|----------------------|-----------------|
| Standard (list, detail, home) | none (default) | `py-4` (16px) |
| Forms (create, edit, settings) | `py-6` | 24px |
| Auth (login, signup, password) | `py-12` | 48px |
| Map / edge-to-edge | empty string | 0px |

| Context | Class | Value |
|---------|-------|-------|
| **Card padding** (compact: forecast, chart, banner) | `p-4` | 16px |
| **Card padding** (full: form, overview, panel) | `p-6` | 24px |
| **Toolbar padding** (filter bars) | `p-3` | 12px |
| **Grid/flex gap** (cards in a grid) | `gap-4` | 16px |
| **Grid/flex gap** (form field groups, 2-col layouts) | `gap-6` | 24px |
| **Section separation** (between page sections) | `mb-6` | 24px |
| **Section separation** (between card groups, form fieldsets) | `mb-8` | 32px |
| **List item spacing** | `space-y-3` | 12px |
| **Form field spacing** | `space-y-6` | 24px |
| **Form field labels** | `mb-2` | 8px |
| **Submit button row** | `gap-3` | 12px |
| **Table/list row padding** | `px-6 py-4` (body) / `px-6 py-3` (header/footer) | |

#### Component System (`templates/components/`)
- **Buttons** (`button.html`): Use `{% include "components/button.html" with variant="primary" label="Save" %}`. Variants: `primary`, `secondary`, `danger`, `accent`, `ghost`. Sizes: `sm`, `md`. Icons: `pencil`, `trash`, `plus`, `arrow-left`, `check`, `x`, `upload`, `swap`. Supports `tag="a"` for links, `alpine_click` for Alpine.js `@click` handlers
- **Badges** (`badge.html`): Use `{% include "components/badge.html" with label="Text" variant="info" %}`. Variants: `info`, `accent`, `success`, `warning`, `danger`, `muted`
- **Alerts** (`alert.html`): Use `{% include "components/alert.html" with variant="info" title="Title" body="Text" %}`. Variants: `info`, `warning`, `success`, `danger`. Optional icon per variant. For complex body content with template vars, use matching color classes directly
- **Delete confirmation** (`delete_modal.html`): Use `{% include "components/delete_modal.html" with title="Delete Session" delete_url=url %}`. Requires `showDelete` in parent `x-data`. Trigger with button component (`alpine_click="showDelete = true"`). Optional `description` parameter.
- **Form fields** (`form_field.html`): Use `{% include "components/form_field.html" with field=form.title %}`. Renders label, widget, help text, and errors. Handles checkbox layout automatically (`CheckboxInput` detected).
- **Spot info box** (`spot_info_box.html`): Use `{% include "components/spot_info_box.html" with spot=spot %}`. Blue info banner showing spot name + country + region.
- **Infinite scroll** (`infinite_scroll_trigger.html`): Use `{% include "components/infinite_scroll_trigger.html" with base_url=url container_id="my-list" %}`. Requires `has_next`, `next_page`, `query_string` in context (provided by `paginate_queryset()`).
- **Back links**: Use `{% include "components/button.html" with variant="ghost" tag="a" href=url icon="arrow-left" label="Back" size="sm" %}`
- **Icons**: Heroicons (inline SVG) — pencil for edit, trash for delete, plus for add, arrow-left for back
- **Hints** (`hint.html`): Use `{% include "components/hint.html" with text="..." %}` for `(?)` tooltips next to section headings. Hover on desktop, tap on mobile. Keep text under ~25 words describing user benefit and feature connections, not implementation details. When adding/changing/removing a non-obvious feature, check if an associated hint needs adding or updating. Constants used in both Python and templates (like `MIN_SESSIONS_FOR_SUGGEST`) must be passed via context, never hardcoded in templates.

## Commands

### Development Setup
```bash
# First time setup (root directory)
uv sync --extra dev
pre-commit install

# Surfhub service setup
cd services/surfhub
uv sync --extra test

# Tailwind CSS (only needed when adding new Tailwind classes in local dev)
# Option 1: Build locally (recommended — keeps hot-reload working)
cd services/surfhub/theme/static_src
npm ci
npm run dev  # watch mode — rebuilds CSS on template changes
# Option 2: docker compose down && docker compose up -d --build
# (works but volume mount overrides container CSS with local copy)

# AI skills and agents (from root directory)
bash tools/setup-ai.sh
```

### VPS Development Environment
The VPS hosts both the production app and a `dev` user for development. Packages are split between the `dev` user and a sudo user to maintain isolation.

```bash
# --- As dev user ---

# Python package manager (installs to ~/.local/bin)
curl -LsSf https://astral.sh/uv/install.sh | sh

# Service dependencies (creates services/surfhub/.venv)
cd services/surfhub && uv sync --extra test

# Playwright CLI for UX screenshots (installs to ~/.npm-global/bin)
npm install -g @playwright/cli@latest
playwright-cli install           # downloads Chromium to ~/.cache/ms-playwright/
playwright-cli install --skills  # adds skill docs to .claude/skills/

# --- As sudo user ---

# Chromium system dependencies (shared libraries, system-wide)
sudo npx playwright install-deps
```

**Playwright usage** (as dev user):
```bash
playwright-cli open https://surfpulse.eu/    # opens headless browser, navigates to URL
playwright-cli screenshot --filename /tmp/screenshot.png  # screenshot current page
playwright-cli screenshot --full-page --filename /tmp/full.png  # full scrollable page
playwright-cli close                         # close browser session
```

### Docker Operations
```bash
# Start full stack (app + observability + task monitoring)
docker compose up -d --build

# Run tests in container
docker compose exec surfhub pytest .

# Connect to container shell
docker compose exec -it surfhub sh

# Shutdown
docker compose down
```

### Testing
```bash
# Run tests (from services/surfhub/)
pytest .

# Run tests in Docker
docker compose exec surfhub pytest .

# Run with coverage
pytest -m "not integration" --cov=. --cov-report=term

# Test a background task
docker compose exec surfhub uv run python manage.py shell -c "
from weather.tasks import update_spot_forecasts
result = update_spot_forecasts.delay()
print(result.get(timeout=10))
"

# Setup periodic tasks
docker compose exec surfhub uv run python manage.py setup_periodic_tasks
```

### Code Quality
```bash
# Format and lint (run from services/surfhub/)
uv run ruff format .
uv run ruff check .
uv run ruff check --fix .  # Auto-fix

# Combined
uv run ruff format . && uv run ruff check .
```

## Architecture

### Application Layers
Views → Services → Data Access (ADR-024). Views handle HTTP (5-15 lines each), services assemble data and apply business rules (organized by capability in `surf/services/`), data access is ORM + weather APIs. Services return dicts or model instances, never HttpResponse. Functions with `_context` suffix build dicts specifically for `render()`.

**Utils vs Services**: `utils.py` holds pure helpers reusable across projects (no DB writes, no business rules, no orchestration). Services hold domain-specific business logic.

| Question | utils | service |
|----------|-------|---------|
| Has business rules / domain decisions? | No | Yes |
| Writes to the database? | No | Yes |
| Orchestrates multiple steps? | No | Yes |
| Reusable in a different project? | Yes | No |
| Pure data transformation or lookup? | Yes | No |

### Services (Docker Compose)
- **Surfhub** (`services/surfhub/`): Django web app on port 8000
- **PostgreSQL 15**: Database with persistent volume
- **Redis 7**: Message broker for Celery
- **Celery Worker**: Background task processing
- **Celery Beat**: Periodic task scheduling (database-backed)
- **Flower**: Task monitoring UI on port 5555
- **Prometheus**: Metrics on port 9090
- **Loki**: Log aggregation on port 3100
- **Grafana**: Visualization on port 3000
- **Alloy**: Log shipping from Docker containers

### Django Apps
- **`surf/`**: Spot management, session tracking, CSV import, recommendations
- **`weather/`**: Forecast data fetching, API integration, weather data caching
- **`users/`**: Email-based authentication, user preferences, email verification

### Key Models
- **`CustomUser`**: Email-based auth (`USERNAME_FIELD = "email"`), preferred_units (metric/imperial), email verification
- **`SurfSpot`**: Coordinates, break type, visibility (private/public). No condition preferences — those live on `UserSurfSpotPreferences`.
- **`UserSurfSpotPreferences`**: Per-user, per-spot condition preferences (swell/wind direction/size/period/speed ranges, tide, sea level) + `is_favorite` flag + `auto_derive_preferences`/`auto_derive_weights` flags + non-nullable `weight_*` fields (stored as 0-100 percentages). Managed via Insights tab HTMX inline editing.
- **`SurfSpotSessionStats`**: Per-user, per-spot aggregated session condition stats (avg + true min/max for swell direction/size/period, wind direction/speed)
- **`SurfLogBase`**: Abstract base for session/check models — shared fields: datetime, crowd/condition ratings, wave_size, comment
- **`SurfSession`**: Extends `SurfLogBase`. Garmin data (distance, waves, speed), personal_rating, favorite, title
- **`SurfSpotCheck`**: Extends `SurfLogBase`. Lightweight log entry (no Garmin data). Can be converted to a full session
- **`WeatherData`**: Comprehensive wave/wind/temperature data, linked to spot + source, created from Open-Meteo or StormGlass APIs
- **`Source`**: Data source identifier (open-meteo, stormglass)

### Data Flow
1. **Forecast caching**: Celery hourly task fetches Open-Meteo forecasts for all spots, saves to DB
2. **Views read from DB**: `weather_service_manager.get_forecast_from_db()` serves cached data, triggers async refresh if stale (>2h)
3. **Historical data**: StormGlass API fetched on-demand for past session dates via Celery tasks with retry logic
4. **Session import**: Garmin CSV upload parsed by `process_garmin_csv_upload_for_spot()` utility
5. **Scoring**: `score_hour()` geometric weighted mean (0-1) per forecast hour against user preferences; `DEFAULT_WEIGHTS` canonical weight defaults
6. **Recommendations**: `SpotRecommendationService` (currently returns user's spots; scoring engine available)

### External APIs & Data Sources
- **Open-Meteo Marine API**: Wave height, swell, wind wave data (free, no key)
- **Open-Meteo Weather API**: Wind, temperature, pressure, cloud cover (free, no key)
- **StormGlass API**: Historical surf conditions (requires `STORMGLASS_API_KEY`, rate-limited)
- **pyTMD + FES2022b**: Offline tide predictions from harmonic constants (no API, local data files)

## Project Structure

```
surf-analytics/
  CLAUDE.md                          # This file
  docker-compose.yml                 # Dev environment (10 services)
  docker-compose.prod.yml            # Production environment
  pyproject.toml                     # Root config (ruff, mypy, pre-commit deps)
  .pre-commit-config.yaml            # Pre-commit hooks (ruff, ast, yaml/json checks)
  .github/workflows/                 # CI/CD pipeline
  .envs/                             # Environment files (.app, .secrets, .postgres, .backup)
  scripts/                           # Deploy scripts (pre-deploy, deploy, post-deploy)
  observability/                     # Prometheus, Loki, Grafana, Alloy configs
  services/surfhub/                  # Main Django service
    manage.py
    pyproject.toml                   # Service deps (Django, Celery, etc.)
    Dockerfile                       # Multi-stage (css-builder, dev, test, prod)
    surfhub/settings/                # base.py, development.py, production.py, testing.py
    surfhub/celery.py                # Celery configuration
    surfhub/units.py                 # Centralized unit conversion utility
    surf/                            # Surf app
      models.py                      # SurfLogBase, SurfSpot, SurfSession, SurfSpotCheck, UserSurfSpotPreferences, SurfSpotSessionStats
      views.py                       # Thin views — HTTP handling, delegates to services
      services/                      # Business logic package (by capability)
        __init__.py                  # Re-exports public API
        analytics.py                 # Chart data, preference derivation, insights context
        forecast.py                  # Forecast serialization, staleness, day/detail context
        queries.py                   # Queryset builders, permissions, spot/session filtering
        weather.py                   # Session/check hourly weather context
        garmin.py                    # Garmin CSV import pipeline
        scoring.py                   # Condition scoring (geometric weighted mean, DEFAULT_WEIGHTS)
        recommendations.py           # Spot recommendation service (stub)
      tasks.py                       # update_spot_session_stats, derive_all_preferences, derive_all_weights
      forms.py                       # CSV upload, spot/session forms
      utils.py                       # Timezone helpers, pagination, datetime formatting
      urls.py                        # /spots/*, /sessions/*
      templates/surf/                # HTMX templates
      tests/                         # Test package
        conftest.py                  # Shared pytest fixtures (user, spot, weather factories)
        test_existing.py             # Original tests (models, views, analytics, CSV)
        test_analytics_collect.py    # _collect_session_weather()
        test_weather_service.py      # get_hourly_weather()
        test_forecast_service.py     # serialize_forecast_day(), context assembly
        test_queries_service.py      # annotate_favorites()
        test_tasks.py                # Task helper stats collection/computation
    weather/                         # Weather app
      models.py                      # WeatherData, Source, TideConstituent, TidePrediction
      services.py                    # WeatherServiceManager, OpenMeteo, StormGlass
      tide.py                        # Tide extraction + prediction service (pyTMD/FES2022b)
      tasks.py                       # Forecast fetching, historical data, tide tasks, cleanup
      tests/                         # Unit, integration, deduplication, tide tests
    users/                           # Users app
      models.py                      # CustomUser
      views.py                       # Signup, settings, email verification
      forms.py                       # Registration, settings forms
      tests.py                       # Auth model, signup, email verification, settings
    theme/                           # Tailwind CSS theme
      static_src/                    # Tailwind config, PostCSS, source CSS
      templates/base.html            # Root base template
  prototypes/                        # Experimental notebooks and scripts
  docs/                              # Documentation
    roadmap.md                         # Product roadmap (5 phases)
    archive/ml-recommendation-plan.md  # ML model development plan
```

## Development Notes

### Timezone Convention
- All timestamps stored in **true UTC** in the database
- Use `get_spot_timezone(spot)` from `surf/utils.py` to get a spot's `ZoneInfo` from coordinates
- Templates: wrap time displays in `{% timezone spot_tz %}...{% endtimezone %}` for spot-local rendering
- List views: show UTC with label via `|date:"g:i A e"`
- Ingestion: always convert local times to UTC before saving (Garmin CSV, manual session create/edit)
- Never use `timezone.make_aware(naive_dt)` without specifying the timezone — it defaults to UTC

### Environment Files
- `.envs/.app.dev`: Dev app config — Django settings, DB/Redis URLs (tracked)
- `.envs/.secrets.dev`: Dev secrets — API keys, email config (untracked)
- `.envs/.postgres.dev`: Dev PostgreSQL credentials (tracked)
- `.envs/.app.prod`: Prod app config (untracked, see `.app.prod.example`)
- `.envs/.postgres.prod`: Prod PostgreSQL credentials (untracked, see `.postgres.prod.example`)
- `.envs/.backup`: Backup script config (untracked, see `.backup.example`)
- `TIDE_MODEL_DIR`: Path to FES2022b model data (default: `/data/fes2022b`). Mounted read-only into celery-worker container. Required for tide constituent extraction.

### Virtual Environments
Each service has its own `.venv` (managed by uv):
- Root `.venv`: Dev tools (ruff, mypy, pre-commit)
- `services/surfhub/.venv`: Django + all service dependencies

### Background Tasks
| Task | Schedule | Description |
|------|----------|-------------|
| `update_spot_forecasts` | Every 3h (crontab :15, aligned to Open-Meteo) | Orchestrator: dispatches per-spot tasks with 2s staggered countdown |
| `fetch_forecast_for_spot` | On-demand / dispatched | Fetch 7-day forecast for single spot |
| `update_spot_session_stats` | 2x/day (0:30, 12:30 UTC) | Recalculate session condition stats (avg + true min/max) for all spots |
| `analyze_historical_data_gaps` | 2x/day (0:45, 12:45 UTC) | Find sessions missing historical weather data |
| `fetch_historical_conditions_date_range` | On-demand | StormGlass historical fetch with retry (3x, 15min delay) |
| `derive_all_preferences` | Daily (1:00 UTC) | Re-derive P25-P75 preference ranges for opted-in spots |
| `derive_all_weights` | Daily (1:15 UTC) | Update scoring weights for opted-in spots (currently writes defaults) |
| `extract_tide_for_spot` | post_save signal on SurfSpot / management cmd | Extract FES2022b harmonic constants for a spot |
| `update_tide_predictions` | Daily (2:00 UTC) | Orchestrator: dispatches per-spot tide prediction with 1s stagger |
| `compute_tide_for_spot` | On-demand / dispatched | Predict 8-day tide heights from stored constants, bulk upsert |
| `backfill_tide_predictions` | Daily (2:15 UTC) | Compute historical tide data for session/check dates missing predictions |
| `compute_tide_for_date` | On-demand / dispatched / post_save signal | Predict 1-day tide heights for a specific date, idempotent |
| `cleanup_old_tide_predictions` | Daily (2:30 UTC) | Delete old TidePrediction rows, preserving session/check dates |
| `merge_spots` | Management cmd | `manage.py merge_spots <src> <tgt> [--apply] [--keep-weather]` — merge duplicate spots |

### Observability
- **Prometheus**: Metrics collection (port 9090) with django_prometheus middleware
- **Loki**: Log aggregation (port 3100)
- **Grafana**: Dashboards (port 3000, anonymous admin access)
- **Alloy**: Ships Docker container logs to Loki

### Periodic Task Management
- Django Admin: `/admin/django_celery_beat/periodictask/`
- Setup command: `python manage.py setup_periodic_tasks`
- Schedules stored in PostgreSQL (no code deploy needed to change)

## Current Status & Roadmap

### Built & Working
- Email-based user auth with verification
- Surf spot CRUD with coordinates, interactive map, public/private visibility, user favorites
- Per-user spot preferences with HTMX inline editing on Insights tab (AnglePicker + form fields)
- Spot merge command for consolidating duplicates (`merge_spots`)
- Auto-suggest preferences from session weather data (P10-P90 percentiles)
- Session tracking with Garmin CSV import, manual entry, bulk operations
- Spot checks (quick observations without surfing, convertible to sessions)
- Today's forecast interactive visualization (SVG compass, sparklines, time slider with tide curve)
- 7-day forecast with HTMX day pagination
- Rating-colored condition charts (6 Plotly charts on Insights tab — sessions + spot checks merged, stacked by rating bucket, color-blind friendly)
- Session detail with historical weather context
- Filtering, sorting, and search for spots and sessions
- Metric/imperial unit conversion
- Offline tide predictions via pyTMD + FES2022b (10-min resolution, smooth curves, exact extremes)
- Background forecast updates (hourly via Celery Beat, staggered per-spot dispatch)
- Session-based spot metric calculation
- HTMX lazy-loaded tabs on spot detail (Insights + Log fetch on first click)
- Infinite scroll pagination for sessions (20/page) and spot checks (5/page in log tab, 20/page on session list)
- Design token system and component library (buttons, badges, alerts, semantic colors)
- Full observability stack
- CI/CD pipeline with automated testing and production deployment

### Current Phase: Core Hardening
- Test coverage expansion (target: 70%+, services layer now covered)
- Data pipeline reliability (cleanup tasks, forecast freshness optimization)
- Tide predictions operational (ADR-027 resolves ADR-007 for tide data)

### Roadmap
See `docs/roadmap.md` for the full 5-phase product roadmap:
1. **Core Hardening** (current) - Data quality, tests, bug fixes
2. **Smart Recommendations** - Scoring engine replacing stub service (core differentiator)
3. **Surf Alerts** - Condition-based notifications for regions/spots
4. **Surf Trip Planner** - Near-future + general planning scenarios
5. **Mobile & Advanced** - PWA, ML recommendations, cross-platform
