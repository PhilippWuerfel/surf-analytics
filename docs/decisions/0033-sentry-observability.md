# ADR 033: Optional Sentry error reporting instead of self-hosted observability

[Decision index](README.md)

**Date**: 2026-09-03
**Status**: Active

**Decision**: Remove the unused development-only Prometheus, Loki, Grafana,
and Alloy stack, including Django Prometheus instrumentation and the public
`/metrics` route. Use optional server-side Sentry error reporting in production,
enabled only when `SENTRY_DSN` is configured. Default PII collection,
request-body and application-log capture, performance tracing, profiling, and
replay remain disabled.

**Rationale**: This is a small, single-application deployment. The self-hosted
stack added four services, collected logs from every Docker container on the
host, and was not deployed or used in production. Sentry covers the current
need for unhandled Django and Celery exception reporting with substantially less operating
overhead. Docker logs and `/health/` remain available for local diagnosis and
deployment checks.

**Alternatives considered**:
- *Keep the stack behind a Compose profile*: rejected because there is no active user or operational requirement for it.
- *Keep `/metrics` for a future scraper*: rejected because an unauthenticated production endpoint and instrumentation overhead should not be retained speculatively.
- *Enable Sentry tracing and PII collection*: rejected until a concrete diagnostic need and privacy review justify the additional data processing.
