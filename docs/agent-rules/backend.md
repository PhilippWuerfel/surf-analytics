# Backend Rules

## Architecture

Views -> services -> ORM-backed data access
([ADR-024](../DECISIONS.md#adr-024-service-layer-as-capability-based-package)).

- Keep views as thin HTTP handlers: validate input, call services, return a response.
- Organize `services/surfhub/surf/services/` by capability, not by entity or god object.
- Services may use the Django ORM directly; do not add repository abstractions without a concrete need.
- Services never return `HttpResponse` or import HTTP, form, view, or message modules.
- Pass `form.cleaned_data` to services, never form objects.
- Functions ending in `_context` build plain template-context dictionaries.

## Utils vs Services

| Question | Utility | Service |
|---|---|---|
| Contains business/domain rules | No | Yes |
| Writes to the database | No | Yes |
| Orchestrates multiple steps | No | Yes |
| Reusable outside this project | Usually | No |
| Pure transformation or lookup | Yes | Not necessarily |

## Typed Data

Follow [ADR-029](../DECISIONS.md#adr-029-pydantic-models--type-hints-for-service-layer):

- Use Pydantic for structured service outputs crossing boundaries, especially JSON payloads and multi-field computed results.
- Keep schemas in app-local `schemas.py` when they reduce ambiguity.
- Do not wrap natural Django model, queryset, or template-context returns only to use Pydantic.
- Type all function parameters and returns.
- Use `from __future__ import annotations` in Python files.
- Guard imports needed only for typing with `TYPE_CHECKING`.
- Use `.model_dump()` when serializing Pydantic payloads for frontend data.

## Data Conventions

- Store measurements in metric units.
- Convert units only through helpers in `services/surfhub/surfhub/units.py`; model methods may delegate to that module but must not contain conversion logic.
- Store timestamps in true UTC.
- Use `get_spot_timezone(spot)` from `services/surfhub/surf/utils.py` for spot-local rendering.
- Convert local ingestion times to UTC before saving.
- Never call `timezone.make_aware(naive_dt)` without an explicit timezone.

## Testing

- Write tests with implementation changes.
- Mark slow or network-dependent tests with `@pytest.mark.integration`.
- Tests use in-memory SQLite with migrations disabled.
- Celery tasks run eagerly in tests.
- Run `make typecheck` for type-heavy changes; it is not part of `make check`.
