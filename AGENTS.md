# AGENTS.md

Operator guide for maintaining Surf Analytics.

## Project

Surf Analytics is a personal surf analytics platform for tracking sessions,
analyzing conditions, and recommending spots. It is a small, early-stage Django
application with no legacy compatibility requirement.

## Always-On Guidance

Before changing repository content, read:

| Rule | Purpose |
|---|---|
| [`golden-rules.md`](docs/agent-rules/golden-rules.md) | Project absolutes for tooling, security, data, and documentation |
| [`agent-behavior.md`](docs/agent-rules/agent-behavior.md) | Reasoning, scope, change, and verification discipline |

## Product Direction

- Personal analytics, not a social-first product.
- Recommendations combine forecasts, session history, and spot checks.
- Prefer a responsive, server-rendered web application; add an API only for a
  concrete cross-platform consumer.
- Prefer simple, maintainable solutions over speculative infrastructure.

## Ask First

- Remove or relocate a significant UI component.
- Add an application or service, make a large architecture change, or add or
  replace a dependency.
- Change behavior contrary to `docs/SPEC.md`, `docs/architecture.md`, or an
  accepted decision.
- Depart from an approved active plan after investigating the conflict.
- Commit, push, publish, deploy, or perform another externally visible action.

## Commands

```bash
make setup         # service dependencies, local config, and frontend assets
make install       # uv sync service dependencies
make assets        # vendored frontend assets and production CSS
make check         # lint + format check + fast tests
make test          # fast tests, excluding integration
make test-all      # all tests, including integration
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

## Task Guidance

Load only what the task needs:

- System boundaries or repo navigation: `docs/architecture.md`
- Product behavior or models: `docs/SPEC.md`
- Python or Django: `docs/agent-rules/python.md`
- Templates, browser behavior, or static source: `docs/agent-rules/web.md`
- Design trade-offs: `docs/agent-rules/design-principles.md`
- Security, permissions, uploads, secrets, or external input:
  `docs/agent-rules/security.md`
- Testing: `docs/agent-rules/testing.md`
- Documentation, rules, plans, decisions, or skills:
  `docs/agent-rules/documentation.md`
- Git operations: `docs/agent-rules/git-workflow.md`
- Deployment or backup operations: `docs/production-deployment-guide.md`,
  `scripts/BACKUP.md`, and `docs/decisions/production-platform.md`
- Existing architecture choices: `docs/decisions/README.md`, then only the
  relevant decision records
- Long-running work: `docs/plans/README.md`, then the relevant active plan
- Documentation review: `.agents/skills/documentation-review/SKILL.md`
- Pre-land review: `.agents/skills/pre-land-review/SKILL.md`
- Browser automation: `.agents/skills/playwright-cli/SKILL.md`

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
docs/                          # Specification, architecture, decisions, plans, rules
.agents/skills/                # Optional repeatable workflows
data/                          # Local datasets and generated working data
```

## Documentation Map

| Document | Purpose |
|---|---|
| `README.md` | Developer onboarding and setup |
| `docs/SPEC.md` | Current product behavior and domain rules |
| `docs/architecture.md` | Current system shape, code map, flows, and boundaries |
| `docs/decisions/README.md` | Current consequential choices and their rationale |
| `docs/ROADMAP.md` | Product direction and future work |
| `docs/plans/README.md` | Current multi-step work and plan lifecycle |
| `docs/agent-rules/README.md` | Task-specific engineering guidance |
| `docs/production-deployment-guide.md` | Production deployment runbook |
| `scripts/BACKUP.md` | Database backup and restore runbook |
| `.agents/skills/README.md` | Repeatable agent workflows |
