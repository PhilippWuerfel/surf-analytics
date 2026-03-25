---
paths:
  - "services/surfhub/**"
---

# Backend Rules

## Architecture Layers
Views -> Services -> Data Access (ADR-024).
- Views: thin HTTP handlers (5-15 lines), validate input, call services, return response
- Services: business logic in `surf/services/` (by capability), return Pydantic models or model instances, never HttpResponse
- Functions with `_context` suffix build dicts for `render()`
- Services never import from `django.http`, `django.forms`, `django.views`, `django.contrib.messages`
- Services can import from `django.db.models`, `django.utils.timezone`, app models, utils
- Views pass `form.cleaned_data` to services, never Form objects

## Utils vs Services

| Question | utils | service |
|----------|-------|---------|
| Has business rules / domain decisions? | No | Yes |
| Writes to the database? | No | Yes |
| Orchestrates multiple steps? | No | Yes |
| Reusable in a different project? | Yes | No |
| Pure data transformation or lookup? | Yes | No |

## Typed Data Structures (ADR-029)
- Service return values use Pydantic models defined in `schemas.py` per app (`surf/schemas.py`, `weather/schemas.py`)
- All function signatures must have type hints (params + return)
- Use `from __future__ import annotations` in all Python files
- Use `TYPE_CHECKING` guard for imports only needed in type hints
- Callers use `.model_dump()` for JSON serialization, `.model_dump_json()` for direct JSON strings
- `make typecheck` runs mypy (not yet in `make check`)

## Code Style
- All data stored in **metric units**; imperial conversion at display layer via `surfhub/units.py` and model `get_as_imperial()` methods

## Timezone Convention
- All timestamps stored in **true UTC** in the database
- Use `get_spot_timezone(spot)` from `surf/utils.py` to get a spot's `ZoneInfo` from coordinates
- Templates: wrap time displays in `{% timezone spot_tz %}...{% endtimezone %}` for spot-local rendering
- List views: show UTC with label via `|date:"g:i A e"`
- Ingestion: always convert local times to UTC before saving
- Never use `timezone.make_aware(naive_dt)` without specifying the timezone

## Testing
- Write tests alongside implementation, run `make check` before marking complete
- Mark slow/network-dependent tests with `@pytest.mark.integration`
- Tests run against in-memory SQLite with migrations disabled (`surfhub/settings/testing.py`)
- Celery tasks run synchronously in tests (eager mode via `surfhub/settings/testing.py`)
