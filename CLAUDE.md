# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

Surf analytics platform for tracking surf sessions, analyzing conditions, and providing personalized spot recommendations. Built with Django, PostgreSQL, Celery, and Redis in a containerized microservices architecture.

## Project Phase

Early-stage — no users, no legacy constraints. Favor speed and simplicity over backward compatibility.
Breaking changes, rewrites, and swapping dependencies are all fine.

## Goals & Vision

- **Personal surf analytics**: Users track their own sessions, analyze conditions at their spots, and get personalized recommendations based on forecast conditions + user session and spotcheck history. This is NOT a social/sharing platform.
- **Mobile-friendly web app**: Responsive PWA-ready design. Future cross-platform via API layer when needed.

## Project Structure

```
services/surfhub/              # Main Django service
  surf/                        # Core app: spots, sessions, spot checks, analytics
  weather/                     # Forecast ingestion, historical data, tide predictions
  users/                       # Email-based auth, preferences
  surfhub/                     # Project config (settings/, celery.py, units.py)
  templates/                   # Global templates + components/
  theme/                       # Tailwind CSS v4 (django-tailwind)
  static/js/                   # Chart colors, condition charts, angle picker
docs/                          # SPEC.md, DECISIONS.md, ROADMAP.md, plans/
.claude/rules/                 # Path-scoped rules (backend, frontend, planning)
observability/                 # Prometheus, Loki, Grafana, Alloy configs
```

## Commands (Makefile)

```bash
make install       # uv sync service deps
make check         # lint + format check + tests (the pre-commit gate)
make format-fix    # auto-format
make test          # fast tests (excludes integration)
make test-all      # all tests including integration
make up            # docker compose up --build -d
make down          # docker compose down
make logs          # docker compose logs -f
make smoke         # up + health check
```

Single test: `cd services/surfhub && uv run pytest path/to/test_file.py::TestClass::test_name`

### Additional setup (one-time)
```bash
uv sync --extra dev && pre-commit install            # root dev tools
cd services/surfhub/theme/static_src && npm run dev  # Tailwind watch mode
bash tools/setup-ai.sh                               # AI skills
```

### Validation
Feature work must pass before completion:
- `make check` — lint, format, tests
- `make smoke` — Docker build, stack up, health check

## Architecture

- **Frontend**: HTMX + Alpine.js + Tailwind CSS v4 — server-rendered, no SPA
- **Service layer**: `surf/services/` organized by capability (`forecast.py`, `analytics.py`, `queries.py`, `recommendations.py`), not by entity
- **Settings**: Split into `surfhub/settings/{base,development,testing,production}.py`
- **Units**: All data stored metric; imperial conversion via `surfhub/units.py`
- **Timezones**: All DB timestamps true UTC; display via `get_spot_timezone(spot)` from `surf/utils.py`
- **Linting**: Ruff for linting + formatting (line length 88, Python 3.12 target)

## Testing

- Integration tests: `@pytest.mark.integration`, excluded from `make test`
- Test DB: in-memory SQLite, no migrations
- Celery: tasks run synchronously in tests (eager mode)
- Key fixtures in `surf/tests/conftest.py`: `user`, `spot`, `source`, `make_session()`, `make_weather()`

## Rules

### Communication
- Be critical, give honest feedback
- Flag risks and tradeoffs proactively

### Engineering
- **DRY**: check existing implementations before writing new code, commands, or docs — extend rather than duplicate. Reference source files instead of copying content. Rename when the current name no longer reflects scope
- **When changes affect models, conventions, or documented behavior**: read `docs/SPEC.md` and `docs/DECISIONS.md` first, flag conflicts, and update relevant docs in the same commit. Add ADR if an architectural choice was made
- Don't add features beyond what's requested
- Write tests alongside implementation, run `make check` before marking complete
- **Removing or relocating significant UI components requires explicit confirmation**

### Git
- Commit messages: imperative mood, start with verb (`Add`, `Fix`, `Remove`), concise

## Documentation

| Doc | Purpose | Use when |
|-----|---------|----------|
| `README.md` | Developer onboarding — project overview, stack, setup, architecture | When features, stack, or architecture change |
| `docs/SPEC.md` | System behavior specs — models, data flows, business rules | Implementing or reviewing system behavior |
| `docs/DECISIONS.md` | ADRs — architectural, UX, package, and domain decisions | Making or reviewing any non-obvious choice |
| `docs/ROADMAP.md` | Feature priorities and upcoming work | Before proposing new features |
| `docs/plans/` | Feature plans — scope, models, acceptance criteria | Before implementing anything large |
| `docs/archive/` | Completed plans — retained for development knowledge | After completing a plan |
