# Testing

## Boundaries

- Pure logic and service behavior: focused pytest tests under the owning app.
- ORM behavior: Django tests using the configured in-memory SQLite test database.
- External protocols and live providers: tests marked `integration`.
- HTTP and permissions: Django client tests covering success, unauthenticated,
  unauthorized, malformed, and failure cases as applicable.
- Visible UI behavior: browser verification at mobile and desktop viewports.
- Docker, settings, Celery, or runtime changes: `make smoke` when practical.

Tests use `surfhub.settings.testing`, disable migrations, and execute Celery
tasks eagerly unless a command explicitly selects another environment.

## Evidence

```bash
make test          # fast suite, excludes integration tests
make test-all      # includes live/network integration tests
make check         # lint, format check, and fast tests
make typecheck     # separate mypy check
make smoke         # build/start, migrate, and check health
```

- Prefer a regression test that demonstrates a reported bug before fixing it.
- Start with a focused node ID; expand to `make check` when risk warrants it.
- Avoid tests that merely mirror implementation details or mock calls.
- Do not report success when prerequisites were absent or all relevant tests
  skipped.
- Report exact commands, outcomes, and important checks not run.
