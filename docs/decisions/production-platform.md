# Production Platform

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

This small project needs a production setup that one or a few maintainers can
operate without a separate platform team or a large observability stack.

## Decision

Run Django, PostgreSQL 15, Redis, Celery workers, Beat, Flower, and nginx with
Docker Compose on one VPS. Store periodic schedules in PostgreSQL through
`django-celery-beat`.

Production refuses to start without required secrets. nginx is the only public
ingress and terminates TLS; Django trusts its forwarded HTTPS signal and applies
secure-cookie and HSTS settings. Use optional DSN-gated Sentry for unhandled
server errors with PII, request bodies, local variables, and log capture off.

## Consequences

- Deployment and database operations remain understandable but share one host
  and failure domain.
- Backups, host security, upgrade discipline, and recovery are project
  responsibilities.
- Docker logs and `/health/` remain the default operational surface.

## Alternatives

- Managed PostgreSQL adds cost and network dependency without a current scale
  need.
- Prometheus, Loki, Grafana, and Alloy were too much unused infrastructure for
  this deployment.
- A silent production secret fallback would turn configuration errors into a
  security failure.
