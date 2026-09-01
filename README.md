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
| Observability | Prometheus + Loki + Grafana + Alloy |
| Package Manager | uv |
| Deployment | Docker Compose + GitHub Actions CI/CD |

## Quick Start

```bash
docker compose up -d --build
```

App runs at `http://localhost:8000`. Grafana at `http://localhost:3000`. Flower (task monitoring) at `http://localhost:5555`.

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

Coding agents should start with [`AGENTS.md`](AGENTS.md). Canonical reusable
skills live in [`.agents/skills/`](.agents/skills/); no global setup script is
required.

## Architecture

Three Django apps inside `services/surfhub/`:

- **surf/** — Spot management, session/check tracking, CSV import, analytics, recommendations
- **weather/** — Forecast fetching (Open-Meteo), historical data (StormGlass), weather caching
- **users/** — Email-based authentication, user preferences, email verification

Background: Celery workers fetch forecasts hourly (staggered per-spot), process historical data on demand, and calculate session statistics.

See [roadmap](docs/ROADMAP.md) for planned features (recommendations, alerts, trip planner).

## Deployment

Docker Compose + GitHub Actions CI/CD. Version tags (`v{MAJOR}.{MINOR}.{PATCH}`) trigger production deployment.

## Observability

- **Prometheus** for metrics (port 9090) with `django_prometheus` middleware
- **Loki** for log aggregation (port 3100)
- **Grafana** for visualization (port 3000)
  - Dashboards: https://grafana.com/grafana/dashboards/?search=django
- **Alloy** for shipping Docker container logs to Loki
  - https://grafana.com/docs/alloy/latest/set-up/install/docker/
  - https://grafana.com/docs/alloy/latest/tutorials/send-logs-to-loki/

## Tools

- https://github.com/cyberjunky/python-garminconnect
- https://github.com/tcgoetz/GarminDB
