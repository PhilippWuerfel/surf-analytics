# Agent Workflow Adoption Report

**Date:** 2026-09-03
**Target:** `surf-analytics` at `724d87f`
**Template:** `agent-workflow` at `83c8246`
**Scope:** Repository guidance and documentation; no application code changed

This is a non-normative change record requested for the adoption. Current rules
and decisions live in the files it links; this report must not become a second
source of truth.

## Result

The repository now follows the template's small, repository-native model:

- `AGENTS.md` is the concise entrypoint and task router.
- Only `golden-rules.md` and `agent-behavior.md` are always loaded.
- Other rules are loaded by task rather than copied into the entrypoint.
- `architecture.md` is the primary repo and system overview.
- Decisions are living topic records, not a permanent chronology.
- Plans exist only while proposed or active; Git is the default history.
- Skills contain repeatable procedures, while `CLAUDE.md` stays a one-line
  compatibility import.

This differs intentionally from a literal template copy. Python/Django and web
guidance have distinct files because they have different triggers in this
project. The general template's coding standards were absorbed into those two
files instead of adding another overlapping layer.

## Rules Added Or Reworked

| Current file | Change and reason |
|---|---|
| `AGENTS.md` | Rewritten as a compact project map, command reference, ask-first boundary, and progressive-disclosure router. Repeated implementation rules were removed. |
| `docs/agent-rules/golden-rules.md` | Added the few project-wide absolutes: declared tooling, server-side trust, private data, metric/UTC storage, secrets, derived assets, and documentation updates. |
| `docs/agent-rules/agent-behavior.md` | Added the template's think/simplify/surgical/evidence loop, adapted to bug reproduction and a small project. |
| `docs/agent-rules/design-principles.md` | Added compact boundary and simplicity preferences; it deliberately avoids stack detail owned elsewhere. |
| `docs/agent-rules/python.md` | Replaced `backend.md` and absorbed applicable coding standards: Django service boundaries, data/time rules, selective Pydantic, typing, uv, and Ruff. |
| `docs/agent-rules/web.md` | Replaced `frontend.md`: server rendering, HTMX/Alpine/Tailwind roles, accessibility, source asset paths, components, and verification. |
| `docs/agent-rules/security.md` | Added trust boundaries for requests, uploads, browser state, ownership, secrets, providers, and production. |
| `docs/agent-rules/testing.md` | Added one source for test boundaries and commands; test detail was removed from language-specific guidance. |
| `docs/agent-rules/documentation.md` | Replaced `documentation-governance.md` with a shorter ownership table and lifecycle rules. |
| `docs/agent-rules/git-workflow.md` | Added safe repository-state, history, and pre-land guidance. |
| `docs/agent-rules/README.md` | Rebuilt as the rule index and always-on/on-demand split. |

`docs/agent-rules/planning.md` was removed. Plan purpose, naming, indexing, and
lifecycle now have one owner in `docs/plans/README.md`.

## Decisions Consolidated

Thirty-two numbered ADR files represented a mixture of durable architecture,
feature implementation history, resolved problems, and current behavior. They
were replaced by nine living topics:

| Living decision | Previous records absorbed |
|---|---|
| `authentication.md` | `0001-email-authentication.md` |
| `backend-architecture.md` | `0006-service-files.md`, `0024-capability-service-layer.md`, `0029-typed-service-boundaries.md` |
| `web-architecture.md` | `0002-server-rendered-frontend.md`, `0018-design-system.md`, `0020-chart-colors.md` |
| `domain-data-model.md` | `0015-shared-spots-user-preferences.md`, `0017-surf-log-models.md` |
| `data-conventions.md` | `0004-metric-first-storage.md`, `0011-unit-conversion.md`, `0014-utc-and-spot-timezones.md` |
| `weather-data.md` | `0003-open-meteo-forecast-provider.md`, `0005-database-first-weather-cache.md`, `0007-stormglass-tide-quality.md`, `0016-staggered-forecast-dispatch.md`, `0027-offline-tide-predictions.md` |
| `recommendation-scoring.md` | `0026-condition-scoring.md`, `0028-manual-tide-preferences.md` |
| `production-platform.md` | `0009-database-backed-celery-beat.md`, `0021-self-hosted-postgresql.md`, `0032-production-security.md`, `0033-sentry-observability.md` |
| `repository-workflow.md` | New: records the adapted agent-workflow and the decision to use Git for routine history |

The following numbered records were removed without a replacement decision
because they described delivered feature details already visible in the spec,
rules, or code: `0012-navigation.md`, `0013-spot-toolbar.md`,
`0019-forecast-visualization.md`, `0022-lazy-loaded-spot-tabs.md`,
`0023-session-list-pagination.md`, `0025-rating-colored-insights.md`,
`0030-tracking-import-flag.md`, and `0031-csv-auto-merge.md`.

`0008-uv-package-manager.md` was also removed as a standalone decision. uv is a
declared project tool in `pyproject.toml`, lock files, Dockerfile, Makefile, and
Python guidance; the old record did not preserve a current trade-off worth an
additional decision file.

`docs/decisions/README.md` now defines the living-record lifecycle and indexes
only current decisions. `docs/decisions/decision.md` is the sole decision
template. Old filenames remain recoverable through Git; keeping redirect files
would recreate the maintenance surface this migration removes.

## Plans And Historical Material

Added:

- `docs/plans/README.md`: current plan index and lifecycle.
- `docs/plans/plan.md`: the only plan template.
- `docs/plans/2026-09-03-workflow-adoption-findings.md`: proposed follow-up for
  issues observed during adoption; no listed issue was fixed in this change.

Renamed `docs/plans/2026_06_13-hardening.md` to
`docs/plans/2026-06-13-hardening.md` and removed its link to an archived planning
tree. Its remaining work stays active and unchanged.

The following completed or superseded material under `docs/archive/` was
deleted. Current behavior or rationale was retained in the spec, architecture,
roadmap, active hardening plan, or living decisions where still relevant:

- `2026-02-28-recommendation-experiments-design.md`
- `2026_03_10-session_condition_analysis.md`
- `2026_03_11-public_surfspots.md`
- `2026_03_12-surf_spot_check.md`
- `2026_03_14-frontend-refactor-remaining.md`
- `2026_03_14-service-layer-refactor.md`
- `2026_03_15-smart-recommendations.md`
- `2026_03_17-tide-predictions.md`
- `fix-weather-timezone-and-fetch-boundary.md`
- `fix-weather-timezone-migration-v2.md`
- `ml-recommendation-plan.md`
- `production-timezone-migration-runbook.md`
- `self-host-postgres-migration.md`
- `timezone-standardization.md`
- `ux-improvement-plan.md`
- `2026_06_13-hardening/00-overview.md`
- `2026_06_13-hardening/01-security.md`
- `2026_06_13-hardening/02-dry-and-dead-code.md`
- `2026_06_13-hardening/03-best-practices.md`
- `2026_06_13-hardening/04-implementation-plan.md`

This deletion is deliberate: the small project does not need an always-growing
repository archive for information already preserved in Git.

## Other Files Changed

| File | Change |
|---|---|
| `docs/architecture.md` | Expanded from a high-level diagram into the canonical runtime, code, boundary, flow, invariant, and dependency map. |
| `docs/ROADMAP.md` | Removed links to deleted numbered ADRs and the archived ML plan; product scope was not otherwise revised. |
| `README.md` | Linked the canonical architecture map and clarified the roadmap role. |
| `.agents/skills/README.md` | Removed the stale governance-file link and kept skill discovery concise. |
| `.agents/skills/documentation-review/SKILL.md` | Routed to the new always-on and documentation rules and adopted the delete-by-default plan lifecycle. |
| `.agents/skills/pre-land-review/SKILL.md` | Aligned review scope, guidance loading, severity, and reporting with the current template. |
| `.gitignore` | Allowed this requested adoption report as the only tracked Markdown file in otherwise local `data/` content. |

`CLAUDE.md` and the Playwright skill were retained unchanged because they are
already thin and project-specific. No template guide or external-reference file
was copied: those explain the template itself and would duplicate upstream
material in the adopting project.

## Findings Kept Out Of This Change

The adoption inspection found deployment, CI, SSH verification, test-environment,
setup, and documentation-ownership concerns. They were not fixed because this
change is limited to the workflow. Evidence, impact, proposals, and discussion
points are in
[`docs/plans/2026-09-03-workflow-adoption-findings.md`](../docs/plans/2026-09-03-workflow-adoption-findings.md).

## Verification Record

- Application test discovery before edits: 508 tests collected successfully.
- `make check`: Ruff passed, 87 Python files were already formatted, and 502
  fast tests passed with 6 integration tests deselected.
- All repository-relative Markdown link targets resolved across 37 current
  Markdown files.
- Double-brace placeholders occur only in `docs/decisions/decision.md` and
  `docs/plans/plan.md`.
- `git diff --check` passed, and final status/diff scope was inspected.
- Browser, Docker smoke, live integration, and mypy checks were not run because
  no application, UI, dependency, Compose, or type contract changed.
