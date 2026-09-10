# Production Platform

**Last reviewed:** 2026-09-10
**Status:** Accepted

## Context

This small project needs a production setup that one or a few maintainers can
operate without a separate platform team or a large observability stack.

## Decision

Run Django on Python 3.14, PostgreSQL 18, Redis 8, Celery workers, Beat, Flower,
and nginx with Docker Compose on one VPS. Store periodic schedules in PostgreSQL
through `django-celery-beat`.

The owner approved these current-stable runtime targets after isolated combined
verification. Existing PostgreSQL 15 installations require a one-time logical
backup/restore into an empty volume; changing the image alone is not an upgrade.
Keep the Compose volume name and use PostgreSQL 18's `/var/lib/postgresql` mount.
The [deployment runbook](../production-deployment-guide.md#postgresql-15-to-18-upgrade)
covers the approved manual preparation before the normal tag-triggered deployment.
This decision describes the intended configuration, not proof of VPS rollout.

Production refuses to start without required secrets. nginx is the only public
ingress, terminates TLS, and owns the externally visible HSTS and nosniff
headers. Django trusts its forwarded HTTPS signal, applies secure-cookie and
aligned HSTS settings, and runs deploy checks with warnings treated as failures.
Use optional DSN-gated Sentry for unhandled Django errors and failed Celery
tasks with PII, request bodies, local variables, and log capture off. Production
settings initialize the SDK for both Django and the worker's Django loader;
SDK auto-integrations provide capture without duplicate task-failure handlers.

Technical task failures must propagate rather than return an error dictionary.
Batches that continue independent items raise the first technical failure after
finishing the batch, producing one event. Normal missing-record and no-data
returns remain quiet. Retry attempts are not reported; exhausted retries and
terminal provider quota/rate-limit failures are. Provider limits do not retry on
an interval that cannot resolve them.

Task events retain exception types, tracebacks, and task identity, but omit task
arguments, payload contexts, extra data, breadcrumbs, and exception message text.
Provider errors and notifications can embed private data in those fields even
with the SDK's default PII capture disabled. This deliberately trades message
detail for privacy; existing Docker logs remain a separate operational surface.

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
