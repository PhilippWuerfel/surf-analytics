# Architecture Decision Records

Index of consequential decisions and their status. ADRs preserve why a choice
was made; they are not an always-loaded rule set. Read only the ADRs relevant
to the task. Current product behavior lives in [`../SPEC.md`](../SPEC.md), the
current system shape in [`../architecture.md`](../architecture.md), and
implementation constraints in [`../agent-rules/`](../agent-rules/).

## Status policy

- **Proposed**: under consideration and not yet binding.
- **Active**: accepted and still constrains relevant changes.
- **Superseded**: replaced by a later ADR; retained to explain history.
- **Resolved**: documented a problem addressed by a later ADR.
- **Archived**: useful implementation history, not a current architecture constraint.
- **Rejected**: considered but never adopted.

Do not renumber or delete ADRs. Add one only when a future maintainer could
reasonably reverse a consequential choice without understanding its trade-offs.
Prefer the specification, an agent rule, a plan, or ordinary code review for
feature behavior and implementation detail.

ADR-010 was never assigned. The gap is retained to preserve stable numbering.

## Current decisions

| ADR | Area | Decision |
|---|---|---|
| [0001](0001-email-authentication.md) | Identity | Email-based authentication |
| [0002](0002-server-rendered-frontend.md) | Architecture | Server-rendered Django with HTMX, Alpine.js, and Tailwind CSS |
| [0003](0003-open-meteo-forecast-provider.md) | Weather | Open-Meteo forecasts and StormGlass historical conditions |
| [0004](0004-metric-first-storage.md) | Data | Metric-first storage |
| [0005](0005-database-first-weather-cache.md) | Weather | Database-first weather caching |
| [0008](0008-uv-package-manager.md) | Tooling | uv for Python dependency management |
| [0009](0009-database-backed-celery-beat.md) | Operations | Database-backed Celery Beat schedules |
| [0011](0011-unit-conversion.md) | Data | Centralized unit conversion |
| [0014](0014-utc-and-spot-timezones.md) | Data | UTC storage and spot-local display |
| [0015](0015-shared-spots-user-preferences.md) | Domain | Shared spots with per-user preferences |
| [0016](0016-staggered-forecast-dispatch.md) | Weather | Staggered per-spot forecast tasks |
| [0017](0017-surf-log-models.md) | Domain | Separate session and spot-check models |
| [0018](0018-design-system.md) | Frontend | Tailwind design tokens and Django components |
| [0021](0021-self-hosted-postgresql.md) | Operations | Self-hosted PostgreSQL |
| [0024](0024-capability-service-layer.md) | Backend | Capability-based service layer decoupled from HTTP |
| [0026](0026-condition-scoring.md) | Recommendations | Geometric condition scoring and preference modes |
| [0027](0027-offline-tide-predictions.md) | Tides | Offline harmonic tide predictions |
| [0028](0028-manual-tide-preferences.md) | Tides | Manual tide preferences rather than auto-derivation |
| [0029](0029-typed-service-boundaries.md) | Backend | Typed service boundaries and selective Pydantic DTOs |
| [0032](0032-production-security.md) | Security | Fail-loud production secrets and HTTPS/HSTS policy |
| [0033](0033-sentry-observability.md) | Operations | Optional Sentry instead of self-hosted observability |

## Historical decisions

| ADR | Status | Notes |
|---|---|---|
| [0006](0006-service-files.md) | Superseded by 0024 | Original service-file organization |
| [0007](0007-stormglass-tide-quality.md) | Resolved by 0027 | Historical tide-provider quality problem |
| [0012](0012-navigation.md) | Archived | Navigation feature history |
| [0013](0013-spot-toolbar.md) | Archived | Spot toolbar implementation |
| [0019](0019-forecast-visualization.md) | Archived | Forecast visualization implementation |
| [0020](0020-chart-colors.md) | Archived | Chart color implementation |
| [0022](0022-lazy-loaded-spot-tabs.md) | Archived | Spot-tab loading implementation |
| [0023](0023-session-list-pagination.md) | Archived | Pagination implementation |
| [0025](0025-rating-colored-insights.md) | Archived | Insights visualization history |
| [0030](0030-tracking-import-flag.md) | Archived | Tracking-import implementation detail |
| [0031](0031-csv-auto-merge.md) | Archived | CSV merge behavior now documented in the specification |

## Task routing

- Authentication or production security: 0001, 0032.
- Frontend architecture or design system: 0002, 0018.
- Weather ingestion or freshness: 0003, 0005, 0016.
- Units or timezones: 0004, 0011, 0014.
- Spots, preferences, sessions, or checks: 0015, 0017.
- Backend/service boundaries or typed payloads: 0024, 0029.
- Recommendation scoring or tide behavior: 0026, 0027, 0028.
- Deployment, scheduling, database, or monitoring: 0009, 0021, 0032, 0033.

Historical ADRs should be loaded only when investigating the evolution of the
corresponding feature or reconsidering an alternative they record.
