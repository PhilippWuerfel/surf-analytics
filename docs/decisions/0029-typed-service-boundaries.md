# ADR 029: Pydantic models + type hints for service layer

[Decision index](README.md)

**Date**: 2026-03-23
**Status**: Active (updated 2026-09-01)

**Decision**: Use Pydantic v2 models for structured DTO-style service outputs that cross boundaries, especially JSON/frontend payloads and multi-field computed results. Do not wrap simple Django model/queryset returns or template context dicts just for the sake of using Pydantic. Keep one `schemas.py` per app when schemas are needed (`surf/schemas.py`, `weather/schemas.py`). Type hints on all function signatures. mypy available via `make typecheck` (not yet in `make check`).

**Key models**: `ForecastDay`, `ForecastHour`, `PreferenceRange`, `ScoreBreakdown` (surf); `TidePoint`, `TideExtreme`, `TidalInfo`, `WeatherRow` (weather).

**Rationale**: Service functions returned untyped dicts everywhere — forecast data, chart data, scoring results. This made it hard to reason about data shapes flowing between services, views, and JS. Pydantic adds runtime validation and IDE support. Early-stage is the best time — no migration burden.

**Conventions**:
- Use Pydantic for DTO-style payloads such as forecast visualization data, tide points/extremes, and scoring breakdowns
- Callers use `.model_dump()` for JSON serialization when a Pydantic payload is rendered into frontend data
- `_context` service helpers may return plain dicts for `render()` contexts
- Query helpers may return Django QuerySets or model instances when that is the natural shape
- Django Forms remain the request-validation layer; Django models remain the persistence/domain-record layer
- Celery tasks may return plain dicts for fire-and-forget task metadata
- `frozen=True` is appropriate for immutable data snapshots
