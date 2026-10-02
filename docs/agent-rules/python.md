# Python And Django

## Structure

Follow the boundaries in
[`backend-architecture.md`](../decisions/backend-architecture.md):

- Views validate HTTP input, establish authorization, call services, and return
  responses.
- Organize `services/surfhub/surf/services/` by capability. Services may use the
  Django ORM but must not depend on HTTP, forms, views, or messages.
- Pass `form.cleaned_data` to services, never form objects.
- Functions ending in `_context` build plain template-context dictionaries.
- Keep pure, reusable transformations in utilities; keep domain rules, database
  writes, and orchestration in services.

## Data And Types

- Convert units through `services/surfhub/surfhub/units.py`.
- Use `get_spot_timezone(spot)` from `services/surfhub/surf/utils.py` for
  spot-local rendering. Convert local ingestion times to UTC before saving.
- Never call `timezone.make_aware(naive_dt)` without an explicit timezone.
- Use Pydantic for structured service outputs crossing boundaries, especially
  JSON payloads and multi-field computed results. Do not wrap natural model,
  queryset, or template-context returns merely to use Pydantic.
- Add type annotations to new and changed function signatures. Use
  `from __future__ import annotations` in new modules and guard typing-only
  imports with `TYPE_CHECKING`.
- Fix type errors at their source. Keep unavoidable suppressions narrow, local,
  and justified.
- Use `.model_dump()` when serializing Pydantic payloads for frontend data.

## Tooling

- Require Python 3.14 or newer and target Django 5.2. Exact runtime patch
  versions are pinned in Docker and CI.
- Manage Python dependencies and lock files with uv; ask before adding or
  replacing dependencies.
- Follow Ruff configuration in the root `pyproject.toml`.
- Prefer clear names and direct control flow. Handle errors where useful context
  or recovery exists; do not silently discard failures.
- Do not hand-edit generated migrations or lock files unless the task explicitly
  requires and verifies that operation.
