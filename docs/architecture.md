# Architecture

Current system map for developers and agents. Stable product and domain contracts
live in [`specs/`](specs/), rationale in [`decisions/`](decisions/), and future
work in [`ROADMAP.md`](ROADMAP.md).

## System Context

Surf Analytics is a containerized Django monolith. Django renders the web UI,
PostgreSQL stores application and weather data, and Celery performs background
work through Redis.

```text
Browser
  -> nginx (production)
    -> Django views -> templates
      -> capability services -> Django ORM -> PostgreSQL
      -> Celery tasks -> Redis -> workers
        -> Open-Meteo / StormGlass
        -> local FES2022b tide data
```

There is no separate SPA or public API application.

## Runtime Components

| Component | Responsibility | Source |
|---|---|---|
| Django / Gunicorn | HTTP, authentication, server rendering, domain orchestration | `services/surfhub/` |
| PostgreSQL 15 | Users, surf records, preferences, schedules, and cached environmental data | `docker-compose*.yml` |
| Celery worker | Forecast, history, tide, analytics, and notification jobs | `surf/tasks.py`, `weather/tasks.py`, `users/tasks.py` |
| Celery Beat | Database-backed periodic scheduling | `django-celery-beat`, configured in Django settings |
| Redis 7 | Celery broker and result backend | `docker-compose*.yml` |
| nginx | Production TLS termination and reverse proxy | `nginx/prod/` |
| Flower | Celery task inspection | Compose service on port 5555 in development |

Development and production use separate Compose files. Production runs the
same Django image for Gunicorn, Celery workers, Beat, and Flower on one host.

## Code Map

| Path | Owns |
|---|---|
| `services/surfhub/surf/` | Spots, sessions, spot checks, preferences, analytics, scoring, and recommendations |
| `services/surfhub/surf/services/` | Capability-oriented domain, query, import, forecast, and presentation services |
| `services/surfhub/weather/` | Provider clients, environmental data, sun calculations, tides, and related tasks |
| `services/surfhub/users/` | Email-based identity, verification, settings, and user tasks |
| `services/surfhub/surfhub/` | Settings, root URLs, Celery configuration, units, and error reporting |
| `services/surfhub/templates/` | Shared templates and reusable Django components |
| `services/surfhub/theme/static_src/` | Tailwind source, first-party JavaScript, and downloaded browser dependencies |
| `prototypes/` | Disposable analysis and provider experiments; not production code |
| `scripts/` | Backup and production deployment operations |
| `docs/` | Current product, architecture, rationale, plans, and engineering rules |

## Boundaries

- Views validate requests, establish permissions, call services, and return
  responses.
- Services are organized by capability. They may use the ORM but do not depend
  on HTTP, forms, views, or Django messages.
- PostgreSQL is the source of truth for application data and the weather cache.
  Request paths read cached data; external fetches run as Celery tasks.
- `SurfSpot` contains shareable location data. Preferences, statistics,
  sessions, and checks remain scoped to a user where required.
- Django templates own server-rendered markup. HTMX handles server interaction,
  Alpine.js local browser state, and Tailwind CSS styling.
- Generated static output and downloaded vendor assets are derived from
  `theme/static_src/` and its build/download scripts.

## Main Data Flows

### Page request

1. A Django view validates input and permissions.
2. The view composes capability services.
3. Services query or update models through the ORM.
4. The view returns a full template or HTMX partial.

### Forecast and history

1. Celery Beat or a user action queues per-spot work.
2. Workers fetch Open-Meteo forecasts or StormGlass historical conditions.
3. Normalized UTC, metric records are stored in `WeatherData`.
4. Pages read the database without waiting on a provider request.

### Tides

1. A worker extracts per-spot harmonic constituents from read-only FES2022b
   files when those files are available.
2. Daily tasks calculate ten-minute tide predictions from stored constituents.
3. Forecast and log views combine predictions with spot-local presentation.

### Static assets

1. npm builds Tailwind CSS from `theme/static_src/src/`.
2. `fetch-vendor-js.sh` downloads pinned browser libraries and verifies hashes.
3. Django `collectstatic` assembles production output served through the
   production web stack.

## Cross-Cutting Invariants

- Store measurements in metric units and convert for display through
  `surfhub/units.py`.
- Store timestamps in true UTC. Render spot-related detail in the spot timezone
  and label UTC list views explicitly.
- Enforce visibility, ownership, and user scope on the server.
- Production must fail on missing required secrets and preserve its HTTPS/HSTS
  boundary.
- Sentry is optional and privacy-conservative; Docker logs and `/health/` are
  the default operational surface.

## External Dependencies

- Open-Meteo: forecast wind and marine conditions, without an API key.
- StormGlass: historical conditions, when its key is configured.
- FES2022b via pyTMD: local tide-constituent extraction and prediction.
- SMTP: account verification and password-reset email.
- Sentry: optional production error reporting.

## Current Decisions

The concise index in [`decisions/README.md`](decisions/README.md) routes readers
to the rationale for these boundaries. Load only records relevant to a change.
