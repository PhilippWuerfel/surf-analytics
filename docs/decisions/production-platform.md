# Production Platform

**Last reviewed:** 2026-10-02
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

Keep nginx on the already selected 1.31 mainline and take reviewed patch updates
with a verified official Alpine multi-platform digest. The closeout selects
1.31.6 for the fixes since 1.31.0 without changing release lines; exact pins live
in Compose. [Upstream release notes](https://nginx.org/en/CHANGES) and
[advisories](https://nginx.org/en/security_advisories.html), image availability,
and local configuration/TLS checks govern subsequent choices. A pin alone is
not production acceptance.

Production refuses to start without required secrets. nginx is the only public
ingress, terminates TLS, and owns the externally visible HSTS and nosniff
headers. Django trusts its forwarded HTTPS signal, applies secure-cookie and
aligned HSTS settings, and runs deploy checks with warnings treated as failures.
Use optional DSN-gated Sentry for unhandled Django errors and Celery exceptions
with PII, request bodies, local variables, and log capture off. Production settings
initialize the SDK; its Celery auto-integration handles propagated exceptions.
Task handlers that swallow technical exceptions explicitly capture them without
changing existing logging, returns, batch continuation, or retry behavior.
Handlers that raise or retry receive no manual capture. Existing specific
missing-record handlers and no-data returns remain quiet.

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
