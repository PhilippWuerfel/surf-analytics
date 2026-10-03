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
with a verified official Alpine multi-platform digest. Exact pins live in
Compose. [Upstream release notes](https://nginx.org/en/CHANGES) and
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

### Dependency security disposition

The owner agreed to retain published Gunicorn/native packages and remaining
image components after the bounded review in
[PR #76](https://github.com/PhilippWuerfel/surf-analytics/pull/76). No additional
actionable external attack path was identified in the inspected application.
Known library defects are not declared fixed or harmless; this is not an
exhaustive audit or a scanner suppression policy.

- Retain the published Gunicorn package rather than a source fork while upstream
  framing fixes await suitable package publication. This relies on nginx request
  buffering and no direct public route to Gunicorn. Before production acceptance,
  the operator must verify these boundaries on the VPS; local proxy tests,
  successful CI/deployment jobs and public HTTPS checks do not establish them.
- Retain native wheels rather than a custom HDF5 build. Tide extraction reads
  operator-provided FES files downloaded directly from AVISO through a read-only
  mount, not user-uploaded datasets or remote netCDF sources. The reviewed HDF5
  [malformed-array](https://github.com/HDFGroup/hdf5/security/advisories/GHSA-gh44-7wpq-622f)
  and [zero-size-name-buffer](https://github.com/HDFGroup/hdf5/security/advisories/GHSA-5c6x-jmgf-f5vc)
  defects remain relevant library limitations; the latter's application call path
  was not established. Celery is not a security sandbox. Keep PROJ networking
  disabled and do not add user-provided TIFF/grid inputs without reassessment.
- The examined OS/build-tool and system-pip findings had no identified relevant
  application path. Production starts installed packages with `uv --no-sync`,
  not pip. Kernel-header metadata does not assess the running VPS kernel. Do not
  redesign the image merely to remove scanner matches.

Take suitable published fixes through ordinary dependency maintenance and check
the affected paths. Reassess when inputs/network paths change or a relevant
advisory establishes a reachable defect, following the
[security assessment rules](../agent-rules/security.md#assessing-security-findings).
The owner remains responsible for release decisions; this disposition is not a
blanket risk waiver or proof of production exposure.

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
