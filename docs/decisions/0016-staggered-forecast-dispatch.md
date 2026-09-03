# ADR 016: Staggered per-spot forecast dispatch

[Decision index](README.md)

**Date**: 2026-03-11
**Status**: Active

**Decision**: Replace synchronous forecast loop in `update_spot_forecasts()` with individual `fetch_forecast_for_spot` tasks dispatched via `apply_async` with 2-second staggered countdown intervals.

**Rationale**: The old approach fetched all spot forecasts in rapid succession within a single task, risking Open-Meteo API rate limiting at scale and providing no per-spot visibility in Flower. Staggered dispatch spreads API load (2s between requests) and gives each spot its own Celery task entry for monitoring and retry.

**Alternatives considered**:
- Synchronous loop with sleep: Blocks the worker for the entire duration, no individual task visibility
- Rate limiter middleware: More complex, doesn't solve the monitoring problem

