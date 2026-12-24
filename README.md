# Surf Analytics

Personal surf analytics platform for tracking sessions, analyzing conditions, and finding the best spots. Built for surfers who want to correlate their performance with weather data and build their own surf knowledge — not a social platform, but a personal tool with the right data.

## Features

- **Session tracking** — Log surf sessions manually or import from Garmin CSV. Track wave count, distance, ratings, and conditions.
- **Spot checks** — Quick condition observations without surfing. Convertible to full sessions.
- **Forecast visualization** — Interactive SVG compass, sparklines, and time slider for today's forecast. 7-day forecast with hourly detail.
- **Session analytics** — Plotly charts showing swell/wind distributions across your sessions. Auto-derived condition preferences from session history.
- **Tide predictions** — Offline harmonic tide predictions (pyTMD + FES2022b) with tide curve on the forecast time slider and tide phase scoring.
- **Spot management** — Public and private spots with per-user preferences, interactive maps, and favorites.
- **Smart recommendations** — Scoring engine based on session history and forecast data (in development, see [roadmap](docs/ROADMAP.md)).

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Django 5.2 + Python 3.14 runtime |
| Database | PostgreSQL 18 |
| Frontend | HTMX + Alpine.js + Tailwind CSS v4 + Basecoat + Django Cotton |
| Background Tasks | Celery + Redis 8 |
| Surf Data | Open-Meteo (forecast) + StormGlass (historical) + pyTMD/FES2022b (tides) |
| Scheduler | Django Celery Beat (database-backed) |
| Maps | Leaflet.js + OpenStreetMap |
| Error Monitoring | Sentry (optional, production only) |
| Package Manager | uv |
| Deployment | Docker Compose + GitHub Actions CI/CD |

## Quick Start

```bash
make setup
make up
make migrate
```

`make setup` creates `.envs/.secrets.dev` from its safe example when needed,
installs the locked Python dependencies, downloads vendored frontend assets,
and builds CSS. The app runs at `http://localhost:8000`; Flower runs at
`http://localhost:5555`. Set `WEB_PORT`, `FLOWER_PORT`, or `POSTGRES_HOST_PORT`
in an ignored root `.env` to publish on other host ports.

Docker must be running and the current user must have Docker socket access.
The setup command also requires `uv`, Node.js, and npm.

A new database has no periodic jobs. To schedule forecast and history updates
locally, run the following; the second command restarts Celery Beat, which
exits if it started before the first migration:

```bash
docker compose exec surfhub uv run python manage.py setup_periodic_tasks
docker compose up -d celery-beat
```

### Restoring Local Data

To restore an existing database dump before running migrations:

```bash
docker compose up -d db-postgres redis
BACKUP_DIR=/absolute/path/to/backups \
  COMPOSE_FILE=docker-compose.yml \
  ./scripts/backup-database.sh --restore YYYY-MM-DD_HHMMSS
make up
make migrate
```

Development API and SMTP values belong in the ignored
`.envs/.secrets.dev`. FES2022b tide files are optional for normal startup; copy
them to `data/ocean/fes2022b/ocean_tide_extrapolated/` when tide-constituent
extraction is needed, or point `FES2022B_DIR` in `.env` at another copy.

### Worktrees

Each Git worktree under `.worktrees/` runs its own Compose project, named after
its directory, with its own database, Redis, and built images:

```bash
git worktree add .worktrees/my-task -b my-task
cd .worktrees/my-task
scripts/worktree-setup.sh                 # or: --restore db_YYYY-MM-DD_HHMMSS.sql.gz
make check smoke test-postgres            # checks run in the worktree
scripts/worktree-teardown.sh
cd ../.. && git worktree remove .worktrees/my-task
```

The setup copies `.envs/.secrets.dev` from the primary checkout, writes the
worktree's `.env` with free host ports and `FES2022B_DIR` pointing at the
primary checkout's FES2022b files (shared read-only, never copied), installs
the host dependencies, builds the assets, starts the stack, and migrates.
`--restore` loads a dump from the primary checkout's `data/db` into the
worktree's new database. The teardown removes the worktree's containers,
volumes, and images, and refuses to run in the primary checkout.

## Development Setup

```bash
# Root: dev tools (ruff, pre-commit)
uv sync --extra dev
uv run pre-commit install

# Service: Django + test dependencies (from repository root)
make install

# Run fast tests (from repository root)
make test

# Format + lint
make format-fix lint

# Tailwind/Basecoat CSS watch mode
cd services/surfhub/theme/static_src && npm run dev
```

`npm run dev` watches the shared `src/styles.css` entry and its imports:
`src/components.css` for Basecoat/Cotton controls, plus `src/spots.css`,
`src/logs.css`, `src/home-map-plan.css` and `src/shell-accounts.css` for page/shell
composition. `npm run build` compiles the same source for production into
`theme/static/css/dist/styles.css`, loaded by `templates/base.html` on all pages.
`make assets` also installs the locked npm dependencies and verifies vendored
browser libraries. Shared component contracts and visualization boundaries are
summarized in [Web UI architecture](docs/architecture.md#web-ui).

Coding agents should start with [`AGENTS.md`](AGENTS.md). Claude Code loads the
same guide through the one-line [`CLAUDE.md`](CLAUDE.md) compatibility import.
Canonical reusable skills live in [`.agents/skills/`](.agents/skills/); no
global setup script is required.

### Validation

`make check` runs lint, formatting and fast tests using SQLite, eager Celery
tasks and disabled migrations. `make test-coverage` measures application Python
code, excluding tests and migrations. From `services/surfhub`, bare `uv run pytest`
also excludes live providers by default. `make typecheck` remains separate; its
existing errors are not a CI gate.

`make test-all` explicitly runs **all tests, including live-provider HTTP calls**.
`make test-live-providers` runs only the two Open-Meteo endpoint compatibility
smoke tests. Run these deliberately for provider-adapter or relevant dependency
changes, not as a routine edit/test loop. Selected live tests fail on provider
errors; an unavailable provider is not a skipped success. Application parsing,
normalization, errors and persistence use synthetic responses in the normal
suite. See [`AGENTS.md`](AGENTS.md#invariants-the-code-does-not-show) for the
markers; from `services/surfhub`, `uv run pytest --run-live-providers -m live_provider`
runs only the live smoke tests. “All” means all tests in the configured Django environment,
not provisioning services or running every CI job.

For PostgreSQL coverage, run `make test-postgres`. It uses this checkout's
running Compose database unless `POSTGRES_HOST` and `POSTGRES_PORT` point at
another disposable one (also set `POSTGRES_DB`, `POSTGRES_USER` and
`POSTGRES_PASSWORD` if they differ from the development defaults). It enables real migrations while retaining isolated email,
cache and eager task settings. pytest creates a separate test database; the
database role needs permission to create it. This does not validate Redis delivery
or live workers.

The `Validate application` GitHub workflow runs on non-draft PRs and manual
dispatch. Draft PRs are skipped until they are marked ready for review. It
checks the fast suite, PostgreSQL 18 migrations/tests and production image
build in separate jobs, with read-only repository permission and no deploy
steps or production secrets. The tag/manual production workflow is separate; its
test job repeats the PostgreSQL 18 migrations, migration drift check,
`make test-postgres` and production image build for the tagged commit before
deploying. Neither workflow runs
live-provider smoke tests, and tag releases do not depend on provider availability.
`make ci` is only an alias for `make check`, not a reproduction of either complete
GitHub workflow.
Deployment changes and production rollout require separate approval.

## Architecture

Three Django apps inside `services/surfhub/`:

- **surf/** — Spot management, session/check tracking, CSV import, analytics, recommendations
- **weather/** — Forecast fetching (Open-Meteo), historical data (StormGlass), weather caching
- **users/** — Email-based authentication, user preferences, email verification

Background: Celery workers refresh forecasts every three hours (staggered
per-spot), fill gaps in historical data twice daily, and calculate session
statistics.
The forecast service also queues a refresh when cached forecasts are stale.

See the [architecture map](docs/architecture.md) for code ownership, runtime
components, and data flows. [Specifications](docs/specs/) describe stable
product and domain behavior, while the [roadmap](docs/ROADMAP.md) tracks future
direction.

## Deployment

Docker Compose + GitHub Actions CI/CD. Version-tag pushes trigger the production
workflow; it accepts `v{MAJOR}.{MINOR}.{PATCH}` with an optional alphanumeric
suffix such as `-rc1`. Manual dispatch can redeploy an existing release tag.
See the [production deployment guide](docs/production-deployment-guide.md) for
SSH trust setup, manual protected-script installation, health gates and recovery
limits.

## Error Monitoring

Production can report unhandled server-side Django and Celery exceptions to
Sentry by setting `SENTRY_DSN`. It is disabled when the variable is empty.
Request bodies, local variables, application logs, and default PII collection
are disabled.
