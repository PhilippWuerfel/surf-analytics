# Branch Cleanup and Agent DX Initiative

**Status:** [Active - plan PR #37](https://github.com/PhilippWuerfel/surf-analytics/pull/37)
**Date:** 2026-09-01
**Source branch:** `hardening-impl`
**Reference snapshot:** `backup/hardening-impl-wip-2026-09-01` (commit `8cf9e13`)
**Target:** a sequence of focused branches and pull requests based on `main`

## Goal

Extract the useful work from `hardening-impl` into small, independently reviewable pull requests while fixing known correctness problems and establishing a portable agentic development setup for OpenCode, Codex, Pi, Claude Code, and supported ChatGPT coding surfaces.

## Why This Plan Exists

`hardening-impl` combines eight commits, product changes, infrastructure hardening, agent guidance, development fixtures, visual regression tooling, binary baselines, and unrelated UI fixes. Merging that branch as one pull request would make review, rollback, and verification unnecessarily risky.

The source branch remains useful as implementation material, but it is not the unit that should land. Its former uncommitted work (seed rework, seed tests, visual script changes, and updated baselines) is preserved on `backup/hardening-impl-wip-2026-09-01` and is reference material only.

## Principles

- Start each independent workstream from the latest `main`.
- Reapply the intended behavior deliberately; do not blindly cherry-pick mixed commits.
- Keep pull requests independently deployable and revertible.
- Preserve `hardening-impl` until all accepted work has landed.
- Do not approve generated visual baselines until their fixture and capture process are deterministic.
- Keep repository instructions provider-neutral where a shared standard exists.
- Add provider-specific adapters only where a client cannot consume the canonical source directly.
- Give every pull request a runnable verification loop and concrete evidence.
- Use a fresh-context review before landing each pull request.

## Proposed Pull Requests

| Order | Branch | Pull request | Dependency | Status |
|---|---|---|---|---|
| 1 | `chore/production-hardening` | Production settings and container hardening | None | [In review (#34)](https://github.com/PhilippWuerfel/surf-analytics/pull/34) |
| 2 | `agent-dx/canonical-guidance` | Canonical agent guidance and portable skills | None | [In review (#33)](https://github.com/PhilippWuerfel/surf-analytics/pull/33) |
| 3 | `test-infra/deterministic-smoke-fixture` | Deterministic development fixture and E2E workflow | PR 2 | Proposed |
| 4 | `test-infra/visual-regression` | Visual regression tooling and approved baselines | PR 3 | Proposed |
| 5 | `fix/button-icon-context` | Button icon template context fix | None | [In review (#35)](https://github.com/PhilippWuerfel/surf-analytics/pull/35) |
| 6 | `fix/chart-midnight-highlights` | Correct cross-midnight chart highlights | None | [In review (#36)](https://github.com/PhilippWuerfel/surf-analytics/pull/36) |

PRs 1, 2, 5, and 6 can be developed and reviewed independently. PR 3 should start after PR 2 lands because it adds a repository skill. PR 4 must start after PR 3 lands because visual capture depends on the fixture contract.

## Source Change Disposition

| Source change | Decision | Destination |
|---|---|---|
| `6424e0b` production security settings | Rework and keep | PR 1 |
| `ad4b856` supply-chain/container changes | Rework and keep | PR 1 |
| `219d143` agent guidance migration | Rework and keep core architecture | PR 2 |
| `34bc635` button icon lookups | Keep after verification | PR 5 |
| Seed portions of `b74d4d5` and the seed rework on `backup/hardening-impl-wip-2026-09-01` | Rewrite around an isolated fixture | PR 3 |
| E2E skill portions of `b74d4d5` | Reduce and keep | PR 3 |
| Visual tooling from `b74d4d5`, `5006538`, and the script changes on `backup/hardening-impl-wip-2026-09-01` | Rework after fixture is stable | PR 4 |
| `e49187e` midnight highlight behavior | Correct coordinate model and keep | PR 6 |
| `f6270f4` broad hardening audit/plan | Do not port as-is | Excluded |
| `docs/agent-setup-audit.md` | Do not port | Excluded |
| Duplicated review workflow text | Keep one canonical implementation only | PR 2 |
| Large copied Playwright reference library | Remove; retain concise project guidance and upstream links | PR 2/3 |
| Baseline images on `backup/hardening-impl-wip-2026-09-01` | Do not port; evidence only | Regenerate in PR 4 |

## Explicitly Out of Scope

- Implementing the unstarted auth, authorization, dead-code, DRY, robustness, or performance phases from the old hardening audit.
- New product functionality.
- Introducing new agent frameworks, MCP servers, package dependencies, or hosted services.
- Making ChatGPT web automatically discover local repository files; that surface requires an explicit project, connected repository, or supplied files.
- Rewriting the application architecture.

## Documentation Policy

- Product behavior changes update `docs/SPEC.md` when applicable.
- Non-obvious architecture, security, or workflow decisions update `docs/DECISIONS.md` in the pull request that establishes them.
- Historical audits should live in a PR description or archive, not in active operator guidance.
- This initiative moves to `docs/archive/` only after all accepted pull requests land or are explicitly cancelled.

## Program-Level Acceptance Criteria

- No mixed pull request contains unrelated production, agent, fixture, visual, and UI work.
- Production images do not synchronize development dependencies at build or runtime.
- Repository-essential agent instructions are self-contained and have one canonical source.
- OpenCode, Codex, and Pi discover canonical instructions and skills without repository-specific duplication.
- Claude Code consumes the same canonical guidance through explicit imports or symlink adapters.
- The seed command cannot modify unrelated user or spot data and is idempotent across clock changes.
- Visual baselines come from a deterministic fixture and every changed image has an intentional explanation.
- Chart highlights and chart data share one coordinate model.
- Every pull request passes its documented verification and a focused pre-land review.

## Plan Index

| Document | Scope |
|---|---|
| [`01-production-hardening.md`](01-production-hardening.md) | Production settings, headers, Docker dependencies, runtime verification |
| [`02-agent-governance.md`](02-agent-governance.md) | Canonical instructions, skills, adapters, review workflow, portability |
| [`03-deterministic-fixture-e2e.md`](03-deterministic-fixture-e2e.md) | Safe fixture contract, tests, E2E smoke workflow |
| [`04-visual-regression.md`](04-visual-regression.md) | Capture/compare behavior, deterministic artifacts, baseline approval |
| [`05-ui-fixes.md`](05-ui-fixes.md) | Independent button and chart bug-fix pull requests |
| [`06-execution-runbook.md`](06-execution-runbook.md) | Safe extraction, branch sequencing, review, and completion procedure |
