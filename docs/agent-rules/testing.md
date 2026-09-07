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
- Persistence, queues, adapters, or external protocols: integration or contract
  tests against a supported implementation.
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
- Mark live-provider and external-protocol tests with `integration`.
- Non-integration tests reject real HTTP through Requests. Mock the external
  boundary in view/unit tests; keep live-provider checks explicitly marked.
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
make test          # fast suite, excludes integration tests
make test-all      # includes live/network integration tests
make test-postgres # PostgreSQL suite with real migrations
make test-coverage # application-only Python coverage
make test-release  # isolated release/SSH/deployment failure paths
make check         # lint, format check, and fast tests
make typecheck     # separate mypy check
make smoke         # build/start, migrate, and check health
```
