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
Use optional DSN-gated Sentry for unhandled server errors with PII, request
bodies, local variables, and log capture off.

Protected deployment scripts are installed manually from the reviewed release.
Required post-deploy setup failures stop the workflow; recovery remains a manual
operator action. The current script stops the stack before building its
replacement. The narrow SSH and health-gate fixes do not add build-before-stop
orchestration or rollback.
See the [deployment runbook](../production-deployment-guide.md) for installation,
verification and recovery limits.

### Handled Celery event minimization

The DSN-gated `before_send` hook in
[`error_reporting.py`](../../services/surfhub/surfhub/error_reporting.py) minimizes
only events with `extra["celery-job"]` and a last exception mechanism marked
`handled=True`. Automatic unhandled Celery and non-task events pass through.
This is additional policy, not a prerequisite for Sentry integration: SDK 2.69.1
already masks Celery arguments with PII off and scrubs named sensitive fields,
but not arbitrary exception text. Removing already-masked arguments is redundant.

The filter deliberately replaces exception messages and removes request, user,
breadcrumbs, `contexts.celery_job`, and extras other than the task name. This
reduces possible data exposure at the cost of error-specific detail, operation
history, and correlation/debugging context where present; it does not establish
that these fields contain sensitive data in this app. Exception types,
stacktraces (without locals), task name/ID, tags, and other contexts remain.
This is not comprehensive anonymization. Existing SDK privacy settings, task
results, and Docker logs are unchanged.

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
