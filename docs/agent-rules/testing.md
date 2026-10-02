# Testing

## Test Observable Behavior

- Test at the narrowest reliable boundary during iteration.
- Prefer a regression test that demonstrates a reported bug before fixing it.
- Avoid tests that only mirror implementation details or prove that a mock was
  called without proving useful behavior.
- Match test scope to risk; trivial documentation or naming changes do not need
  ceremonial tests.

## Choose The Right Boundary

- Pure logic: focused unit tests.
- Persistence, queues, and external protocols: integration or contract tests
  against supported, disposable implementations where practical. Real database
  and broker tests are appropriate for CI; they are not live-provider tests.
- Provider adapters: deterministic tests with synthetic responses for parsing,
  mapping, units/time, errors/timeouts/rate limits, and downstream persistence.
  Keep live-provider smoke tests small and focused on request/response
  compatibility, not application behavior or current environmental values.
- HTTP, API, and UI behavior: exercise critical user-visible paths.
- Security behavior: cover applicable success, unauthenticated, unauthorized,
  malformed, and failure cases.
- Build, deployment, or runtime changes: run the production build and an
  appropriate smoke test.

## Keep Tests Trustworthy

- Keep core development and test paths usable without unnecessary production
  dependencies when practical.
- Test substitutes must not silently turn a real failure into apparent success.

## Verification

- Start with the focused check documented by the repository.
- Expand to the aggregate project check before landing when the change warrants
  it.
- Required build, migration, deployment, and validation steps must fail the
  operation when they fail. Classify best-effort steps explicitly and never
  report success while required state is unknown.
- A required integration check must fail clearly when its prerequisites are
  absent; it must not skip all relevant tests and report success.
- For UI changes, verify supported viewport, keyboard, focus, touch, and pointer
  behavior as applicable.
- Report exact commands and outcomes, including important checks that could not
  be run.

## Django Test Environment

- Use `surfhub.settings.testing` for the fast Django suite.
- Keep migrations disabled and Celery tasks eager in that environment.
- Use `integration` for tests requiring services outside the isolated test
  environment. Mark live-provider smoke tests with both `integration` and
  `live_provider`; database/broker tests do not need the latter.
- Pytest deselects `live_provider` tests unless `--run-live-providers` is supplied.
  Real HTTP through Requests requires both that option and the `live_provider`
  marker. The `integration` marker alone never grants provider access. Mock the
  HTTP boundary in application tests, not the parsing or persistence under test.
- Run live smoke tests explicitly for provider-adapter or relevant dependency
  changes. They are not automatic PR or tag-release checks. Once selected,
  provider failures must fail the check; do not skip missing prerequisites or
  retry until green. An unrun live check is missing evidence, not a pass.
- Isolated tests use an in-memory Celery broker/result backend and eager tasks;
  they must not require an available Redis service.
- Use `surfhub.settings.testing_postgres` for the separate PostgreSQL suite. It
  retains isolated test email/cache and eager Celery, but uses the configured
  PostgreSQL connection and enables migrations. Supply a disposable database;
  pytest needs permission to create its own test database. This suite does not
  establish real broker/worker behavior.

## Project Commands

These commands are intentionally repeated here as a task-local quick reference:

```bash
make test                # fast suite, no integration or live-provider tests
make test-all            # ALL tests, explicitly including live-provider HTTP
make test-live-providers # only live-provider request/response smoke tests
make test-postgres       # PostgreSQL suite with real migrations, no live providers
make test-coverage       # application-only Python coverage, no live providers
make check               # lint, format check, and fast tests
make typecheck           # separate mypy check
make smoke               # build/start, migrate, and check health
```

Bare `uv run pytest` does not opt into live providers. From `services/surfhub`,
`uv run pytest --run-live-providers -m live_provider` runs only live smoke tests.
`make test-all` supplies the opt-in and runs every test in the configured Django
settings; it does not also provision PostgreSQL/Redis or run every CI job.
