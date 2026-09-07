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
| Backend | Django 5.2 + Python 3.12+ |
| Database | PostgreSQL 15 |
| Frontend | HTMX + Alpine.js + Tailwind CSS v4 |
| Background Tasks | Celery + Redis |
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
`http://localhost:5555`.

Docker must be running and the current user must have Docker socket access.
The setup command also requires `uv`, Node.js, and npm.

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
extraction is needed.

## Development Setup

```bash
# Root: dev tools (ruff, pre-commit)
uv sync --extra dev
pre-commit install

# Service: Django + dependencies
cd services/surfhub
uv sync --extra test

# Run tests
pytest .

# Format + lint
uv run ruff format . && uv run ruff check .

# Tailwind CSS watch mode (for new utility classes)
cd services/surfhub/theme/static_src && npm run dev
```

Coding agents should start with [`AGENTS.md`](AGENTS.md). Claude Code loads the
same guide through the one-line [`CLAUDE.md`](CLAUDE.md) compatibility import.
Canonical reusable skills live in [`.agents/skills/`](.agents/skills/); no
global setup script is required.

### Validation

`make check` runs lint, formatting and fast tests using SQLite, eager Celery
tasks and disabled migrations. `make test-coverage` measures application Python
code, excluding tests and migrations. `make test-all` also includes live-provider
tests. `make typecheck` remains separate; its existing errors are not a required gate.

For PostgreSQL coverage, point `POSTGRES_HOST`, `POSTGRES_DB`, `POSTGRES_USER`,
`POSTGRES_PASSWORD` and `POSTGRES_PORT` at a disposable local database and run
`make test-postgres`. It enables real migrations while retaining isolated email,
cache and eager task settings. pytest creates a separate test database; the
database role needs permission to create it. This does not validate Redis delivery
or live workers.

The `Validate application` GitHub workflow runs on PRs, main pushes and manual
dispatch. It checks the fast suite, PostgreSQL 15 migrations/tests and production
image build in separate jobs, with read-only repository permission and no deploy
steps or production secrets. `make test-release` checks isolated release failure
paths (including a local OpenSSH server). The separate release workflow reuses
validation at the exact tag SHA before deployment; see the
[deployment guide](docs/production-deployment-guide.md) for required host-key
configuration, protected-script installation and recovery procedures.

`Dependency and extended reports` runs separately on PRs, every Monday, and
manual dispatch. It reports live integration tests, mypy, Python lockfile
advisories (root/service, all groups and extras for the audit interpreter), npm
lockfile advisories, and production image OS/language advisories. Isolated,
version-pinned pip-audit and checksum-pinned Trivy do not enter runtime
dependencies. JSON/text artifacts are kept for 14 days. Findings and failed
measurements make their report jobs fail visibly; these reports are not part of
the required fast/release validation while existing findings are triaged.
Do not treat them as clean or approve a release's security risk implicitly.

The same workflow verifies downloaded vendor checksums and reports upstream
Alpine, HTMX, Leaflet and Plotly versions. It reports pre-commit pin updates in a
checkout-only diff without creating commits or PRs. Outdated pins fail those
report jobs; review compatibility and checksums before changing them.
Dependabot covers uv, npm, Docker/Compose and Actions with a limit of three open
PRs per configured ecosystem/directory and grouped minor/patch updates. Its jobs
also require non-colliding remote branch names; configuration alone does not
prove updater operation.

## Architecture

Three Django apps inside `services/surfhub/`:

- **surf/** — Spot management, session/check tracking, CSV import, analytics, recommendations
- **weather/** — Forecast fetching (Open-Meteo), historical data (StormGlass), weather caching
- **users/** — Email-based authentication, user preferences, email verification

Background: Celery workers fetch forecasts hourly (staggered per-spot), process historical data on demand, and calculate session statistics.

See the [architecture map](docs/architecture.md) for code ownership, runtime
components, and data flows. [Specifications](docs/specs/) describe stable
product and domain behavior, while the [roadmap](docs/ROADMAP.md) tracks future
direction.

## Deployment

Docker Compose + GitHub Actions CI/CD. Version tags (`v{MAJOR}.{MINOR}.{PATCH}`) trigger production deployment.

## Error Monitoring

Production can report unhandled server-side Django and Celery exceptions to
Sentry by setting `SENTRY_DSN`. It is disabled when the variable is empty.
Request bodies, local variables, application logs, and default PII collection
are disabled.

## Tools

- https://github.com/cyberjunky/python-garminconnect
- https://github.com/tcgoetz/GarminDB
