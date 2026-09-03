# AGENTS.md

Canonical operator guide for development agents working in this repository.
This file is self-contained: user-level instructions may add personal
preferences, but repository work must not depend on untracked global files.

## Project

Surf analytics platform for tracking surf sessions, analyzing conditions, and
providing personalized spot recommendations. Built with Django, PostgreSQL,
Celery, and Redis as one containerized Django application.

The project is early-stage with no users or legacy constraints. Favor simple,
maintainable solutions over compatibility layers.

## Product Direction

- Personal surf analytics, not a social-first platform.
- Recommendations combine forecasts, session history, and spot checks.
- Responsive, PWA-ready server-rendered web app.
- Add an API layer only when a concrete cross-platform need exists.

## Working Approach

- Inspect existing code and relevant docs before proposing or changing code.
- Reproduce bugs in the closest user-facing setting before fixing them when feasible.
- Make the smallest correct change and avoid unrelated refactors.
- Reuse existing libraries, utilities, and project patterns.
- State material assumptions; ask when requirements have multiple valid interpretations.
- Add or update tests with behavior changes and run the closest verification.
- Treat generated output, tool claims, and screenshots as evidence to inspect, not automatic proof.
- Never revert or overwrite unrelated work in a dirty worktree.

## Project Rules

- For model, convention, or documented behavior changes, read `docs/SPEC.md`,
  `docs/architecture.md`, and only the relevant ADRs from `docs/decisions/`.
- Add an ADR only for a non-obvious architecture, UX, package, security, or
  domain decision.
- Use Django templates with HTMX, Alpine.js, and Tailwind CSS v4. Do not
  introduce React, Next.js, Vue, or SPA architecture.
- Do not duplicate source-of-truth docs, rules, or workflows in compatibility files.
- Do not edit generated/static output when a source file exists.

## Ask First

- Remove or relocate a significant UI component.
- Make a large architecture change, add an app/service, or swap a dependency.
- Delete architecture-significant docs, plans, decisions, or skills.
- Change behavior contrary to `docs/SPEC.md`, `docs/architecture.md`, an active
  ADR, or an active plan.
- Install dependencies or tools.
- Commit, push, publish, deploy, or perform another externally visible action.

## Commands

```bash
make setup         # fresh-clone dependencies, local config, and frontend assets
make doctor        # read-only local setup and runtime diagnostics
make install       # uv sync service dependencies
make assets        # vendored frontend assets and production CSS
make vendor        # download vendored Alpine, HTMX, Leaflet, and Plotly assets
make check         # lint + format check + fast tests
make lint          # ruff check
make format        # format check (no fix)
make format-fix    # apply formatting
make docs-check    # docs, ADR, skill, and agent-discovery invariants
make test          # fast tests, excluding integration
make test-all      # all tests, including integration
make typecheck     # mypy for Django apps/project
make up            # docker compose up --build -d
make down          # docker compose down
make logs          # docker compose logs -f
make smoke         # start, migrate, and verify the service container
```

Single test:

```bash
cd services/surfhub && uv run pytest path/to/test_file.py::TestClass::test_name
```

## Verification

- Small change: run the closest relevant test or check.
- Feature work: run `make check` before completion.
- Docker/runtime change: run `make smoke` when practical.
- Type-heavy Python change: run `make typecheck`.
- UI change: verify affected desktop and mobile flows in a browser.
- Agent/docs change: run `make docs-check`.

## Task-Specific Guidance

Load only the guidance relevant to the task:

- Backend/service: `docs/agent-rules/backend.md`
- Template/theme/static source: `docs/agent-rules/frontend.md`
- Medium/large feature or refactor: `docs/agent-rules/planning.md`, then
  `docs/SPEC.md`, `docs/architecture.md`, and relevant ADRs
- Docs/rules/skills/agent setup: `docs/agent-rules/documentation-governance.md`
- Architecture or decision changes: `docs/architecture.md`, then use
  `docs/decisions/README.md` to load only relevant ADRs
- Branch/diff review: `.agents/skills/pre-land-review/SKILL.md`
- Browser automation: `.agents/skills/playwright-cli/SKILL.md`

## Project Map

```text
services/surfhub/              # Main Django service
  surf/                        # Spots, sessions, checks, analytics
  weather/                     # Forecasts, historical data, tides
  users/                       # Email auth and preferences
  surfhub/                     # Project settings and Celery configuration
  templates/                   # Global templates and components
  theme/                       # Tailwind source and frontend source assets
  static/js/                   # Generated collectstatic output; do not edit
docs/                          # Specification, decisions, roadmap, plans, rules
  decisions/                  # One detailed ADR per file plus compact index
.agents/skills/                # Canonical reusable agent skills
```

## Documentation Map

| Document | Purpose |
|---|---|
| `README.md` | Developer onboarding and setup |
| `docs/SPEC.md` | Product behavior, models, and business rules |
| `docs/architecture.md` | Current system shape and cross-cutting invariants |
| `docs/decisions/README.md` | Decision index and task-to-ADR routing |
| `docs/ROADMAP.md` | Priorities and future work |
| `docs/plans/` | Active implementation plans |
| `docs/archive/` | Completed historical plans |
| `docs/agent-rules/` | Task-specific implementation guardrails |
| `.agents/skills/` | On-demand repeatable workflows |
