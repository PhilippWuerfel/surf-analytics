# Production Platform

**Last reviewed:** 2026-09-08
**Status:** Accepted

## Context

This small project needs a production setup that one or a few maintainers can
operate without a separate platform team or a large observability stack.

## Decision

Run Django, PostgreSQL 15, Redis, Celery workers, Beat, Flower, and nginx with
Docker Compose on one VPS. Store periodic schedules in PostgreSQL through
`django-celery-beat`.

Production refuses to start without required secrets. nginx is the only public
ingress, terminates TLS, and owns the externally visible HSTS and nosniff
headers. Django trusts its forwarded HTTPS signal, applies secure-cookie and
aligned HSTS settings, and runs deploy checks with warnings treated as failures.
Use optional DSN-gated Sentry for unhandled server errors with PII, request
bodies, local variables, and log capture off.

Protected deployment scripts are installed manually from the reviewed release.
Required post-deploy setup failures stop the workflow; recovery remains a manual
operator action. The current script stops the stack before building its
replacement. The narrow SSH and health-gate fixes do not add build-before-stop
orchestration or rollback.
See the [deployment runbook](../production-deployment-guide.md) for installation,
verification and recovery limits.

## Consequences

- Deployment and database operations remain understandable but share one host
  and failure domain.
- Backups, host security, upgrade discipline, and recovery are project
  responsibilities.
- Docker logs and `/health/` remain the default operational surface.
- Deployment failure is visible without adding rollback or rollout machinery.

## Alternatives

- Managed PostgreSQL adds cost and network dependency without a current scale
  need.
- Prometheus, Loki, Grafana, and Alloy were too much unused infrastructure for
  this deployment.
- A silent production secret fallback would turn configuration errors into a
  security failure.
- Emitting the same security header from Django and nginx can produce duplicate
  or conflicting externally visible policy.
