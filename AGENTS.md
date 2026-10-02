# AGENTS.md

Operator guide for maintaining Surf Analytics.

## Project

Surf Analytics is a web application for tracking surf sessions,
analyzing surf and weather conditions, and recommending surf spots.
It is a small, early-stage Django application with no legacy compatibility requirement.

## Always-On Guidance

Before changing repository content, read:

| Rule | Purpose |
|---|---|
| [`golden-rules.md`](docs/agent-rules/golden-rules.md) | Project absolutes for tooling, security, data, and documentation |
| [`agent-behavior.md`](docs/agent-rules/agent-behavior.md) | Reasoning, scope, change, and verification discipline |

## Ask First

Pause and ask before making these changes:

- Remove or relocate a significant UI component.
- Add an application or service, make a large architecture change, or add or
  replace a dependency.
- Change product behavior or system boundaries in a way that conflicts with a
  relevant specification, `docs/architecture.md`, or an accepted decision.
- Depart from an approved active plan after investigating the conflict.
- Commit, push, publish, deploy, or perform another externally visible action.

## Commands

```bash
make setup         # service dependencies, local config, and frontend assets
make install       # uv sync service dependencies
make assets        # vendored frontend assets and production CSS
make check         # lint + format check + fast tests
make test          # fast tests, excluding integration and live providers
make test-all      # ALL tests, explicitly including live-provider HTTP
make test-live-providers # only live-provider compatibility smoke tests
make test-postgres # real PostgreSQL migrations/tests, no live providers
make typecheck     # mypy; separate from make check
make up            # build and start the development stack
make down          # stop the development stack
make logs          # follow Compose logs
make migrate       # run Django migrations in the service container
make smoke         # start, migrate, and verify the service
```

Single test:

```bash
cd services/surfhub && uv run pytest path/to/test_file.py::TestClass::test_name
```

Bare pytest deselects live-provider tests. See the
[testing rules](docs/agent-rules/testing.md) for explicit live-test invocation;
`make test-all` opts in, but does not provision database or broker services.

## Task Guidance

Load only what the task needs:

- System boundaries or repo navigation: `docs/architecture.md`
- Engineering guidance: `docs/agent-rules/README.md`, then the relevant rule
- Product or domain behavior: `docs/specs/README.md`, then only the relevant
  topic specification
- Deployment or backup operations: `docs/production-deployment-guide.md`,
  `scripts/BACKUP.md`, and `docs/decisions/production-platform.md`
- Existing architecture choices: `docs/decisions/README.md`, then only the
  relevant decision records
- Long-running work: `docs/plans/README.md`, then the relevant active plan
- Repeatable review and browser procedures: `.agents/skills/README.md`, then the
  relevant skill

## Repository Map

```text
services/surfhub/              # Main Django service and locked environment
  surf/                        # Spots, sessions, checks, analytics, recommendations
    services/                  # Capability-oriented domain and query services
  weather/                     # Forecast, history, sun, and tide logic
  users/                       # Email authentication and user preferences
  surfhub/                     # Settings, URLs, Celery, and error reporting
  templates/                   # Shared Django templates and components
  theme/static_src/            # Tailwind, JavaScript, and vendor sources
prototypes/                    # Non-production experiments and provider probes
scripts/                       # Backup and production deployment operations
docs/                          # Specifications, architecture, decisions, plans, rules
.agents/skills/                # Optional repeatable workflows
data/                          # Local datasets and generated working data
```

## Documentation Map

| Document | Purpose |
|---|---|
| `README.md` | Developer onboarding and setup |
| `docs/specs/README.md` | Stable product and domain contracts by topic |
| `docs/architecture.md` | Current system shape, code map, flows, and boundaries |
| `docs/decisions/README.md` | Current consequential choices and their rationale |
| `docs/ROADMAP.md` | Product direction and future work |
| `docs/plans/README.md` | Current multi-step work and plan lifecycle |
| `docs/agent-rules/README.md` | Task-specific engineering guidance |
| `docs/production-deployment-guide.md` | Production deployment runbook |
| `scripts/BACKUP.md` | Database backup and restore runbook |
| `.agents/skills/README.md` | Repeatable agent workflows |
