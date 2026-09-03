# Architecture

Current system shape and cross-cutting invariants. This is a map, not a history
log. Detailed product behavior belongs in [`SPEC.md`](SPEC.md), implementation
constraints in [`agent-rules/`](agent-rules/), and rationale in the relevant
[`decisions/`](decisions/) record.

## System shape

Surf Analytics is a containerized Django monolith backed by PostgreSQL, Celery,
and Redis. Django renders the web application; there is no separate SPA or API
application.

```text
Browser
  -> nginx
    -> Django views and templates
      -> capability-based services
        -> Django ORM -> PostgreSQL
        -> Celery tasks -> Redis -> workers
          -> forecast and historical weather providers
          -> local harmonic tide prediction
```

## Application boundaries

- Django views validate HTTP input, call services, and return responses.
- Services are organized by capability and may use Django ORM directly, but do
  not depend on HTTP, forms, views, or messages.
- PostgreSQL is the source of truth for application and cached weather data.
- External weather calls happen in background tasks; views read cached data.
- Django templates, HTMX, Alpine.js, and Tailwind CSS implement the UI.
- Add an API layer only for a concrete cross-platform consumer.

## Domain boundaries

- `SurfSpot` holds shareable spot metadata and visibility.
- User-specific spot preferences and statistics remain scoped by user and spot.
- `SurfSession` and `SurfSpotCheck` are distinct records sharing an abstract
  surf-log base.
- Measurements are stored in metric units.
- Timestamps are stored in true UTC and rendered in spot-local time where the
  surf context provides a location.

## Data and asynchronous work

- Open-Meteo supplies forecasts; StormGlass supplies historical conditions.
- Weather is cached in PostgreSQL before it reaches a request path.
- Forecast refreshes are dispatched as staggered per-spot Celery tasks.
- django-celery-beat stores periodic schedules in PostgreSQL.
- Tide predictions are generated locally from stored FES2022b harmonic
  constituents through pyTMD.

## Deployment and operations

- Production runs Django, PostgreSQL, Redis, Celery, and nginx through Docker
  Compose on one host.
- Production configuration fails closed on missing secrets and enforces the
  documented HTTPS/HSTS posture.
- Sentry error reporting is optional and DSN-gated. Docker logs and the health
  endpoint remain the default operational surface.

## Where to read next

- Backend and service changes: [`agent-rules/backend.md`](agent-rules/backend.md)
  and ADRs [0024](decisions/0024-capability-service-layer.md) and
  [0029](decisions/0029-typed-service-boundaries.md).
- Frontend changes: [`agent-rules/frontend.md`](agent-rules/frontend.md) and
  ADRs [0002](decisions/0002-server-rendered-frontend.md) and
  [0018](decisions/0018-design-system.md).
- Behavior or model changes: [`SPEC.md`](SPEC.md) and the relevant entry in the
  [decision index](decisions/README.md).
- Medium or large work: [`agent-rules/planning.md`](agent-rules/planning.md).
