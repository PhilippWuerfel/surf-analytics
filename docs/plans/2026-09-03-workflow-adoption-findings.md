# Workflow Adoption: Remaining Follow-Up Findings

**Date:** 2026-09-03
**Last reviewed:** 2026-10-02
**Status:** Proposed remaining decisions; several original findings are resolved

## Outcome

Resolve the remaining repository risks identified during workflow adoption
without reopening merged fixes or treating unapproved proposals as implementation
scope.

The [hardening plan](2026-06-13-hardening.md) owns authentication, authorization,
external timeouts, correctness, dead code and query efficiency. Dependency
maintenance is separate; the
[production platform decision](../decisions/production-platform.md#dependency-security-disposition)
owns the retained security rationale. Do not duplicate that work here.

## Current Baseline

These original findings no longer describe the checkout:

- Required post-deploy steps fail closed, and the Django deploy check treats
  warnings as failures. Runtime `collectstatic` was removed in favor of image-time
  collection ([merged PR 34](https://github.com/PhilippWuerfel/surf-analytics/pull/34)).
  Exact container readiness and successful HTTP 200 checks are implemented in
  [merged PR 41](https://github.com/PhilippWuerfel/surf-analytics/pull/41).
  The [production platform decision](../decisions/production-platform.md) owns
  the accepted fail-closed/manual-recovery policy; the
  [deployment runbook](../production-deployment-guide.md) owns commands and limits.
  PR 41 records operator acceptance of maintenance interruption for that rollout.
  The script still stops before building; broader deployment-order proposals
  require separate scope and approval, not a prerequisite added retrospectively
  to the accepted narrow rollout.
- Non-deploying PR CI and isolated SQLite/PostgreSQL validation are implemented
  in [merged PR 39](https://github.com/PhilippWuerfel/surf-analytics/pull/39).
  [README validation guidance](../../README.md#validation) describes their scope.
- Strict SSH host verification, literal shell inputs and read-only workflow
  permissions are implemented in
  [merged PR 40](https://github.com/PhilippWuerfel/surf-analytics/pull/40).
  Host-key setup and rotation have a canonical home in the deployment runbook.
- README setup uses `uv run pre-commit install` and repository-root Make targets,
  avoiding the original PATH and working-directory assumptions. A full clean-
  checkout onboarding run has not been performed as part of this docs review.
- The [topic specifications](../specs/README.md) replace the monolithic spec.
  README now matches the three-hour schedule in
  `services/surfhub/surf/management/commands/setup_periodic_tasks.py`; the
  four-hour staleness threshold lives in `surf/services/forecast.py` under that
  service. The [surf-log contract](../specs/surf-logs.md) describes Garmin-only
  automatic enrichment and warnings for manual overlap, matching the current
  import service and views. No generic manual-session merge is promised.
- The [roadmap](../ROADMAP.md) retains future direction rather than completed-work
  inventories and snapshot test counts.

Merged code and a successful deployment workflow do not independently establish
current host configuration, script identity, backup recoverability or public
service health. Keep those observations separate from repository verification.

## Remaining Decisions And Verification

### 1. Release verification and approval boundary

The production workflow remains tag/manual-triggered. Its test job uses
development settings, PostgreSQL 18, Redis and real migrations, while
`ci.yml` uses isolated tests and PostgreSQL 18. PostgreSQL/Redis workflow pins
now match Compose. `make ci` remains the local fast check alias, not either
complete remote workflow. Neither workflow runs live-provider smoke tests;
[`AGENTS.md`](../../AGENTS.md#invariants-the-code-does-not-show) defines their explicit invocation.
The README states these boundaries rather than implying equivalence.

**Decision needed:** determine whether the release workflow should reuse the
isolated validation path and whether manual production dispatch needs a GitHub
environment approval. Neither is implemented by PRs 39–41. Runtime version
changes remain ordinary dependency maintenance; do not upgrade databases or
expand deployment policy from this documentation task.

### 2. Verify onboarding from a clean checkout

The documented commands no longer require a globally installed `pre-commit` or
`pytest`, and the frontend command starts from the repository root.

**Remaining verification:** run the documented setup on a clean environment with
the stated prerequisites and confirm the hooks, assets and local app work. A
static review of command paths is not equivalent to this check.

### 3. Resolve global spot uniqueness

The combination of spot name and coordinates is globally unique, as enforced by
`SurfSpot` and documented in the [spot specification](../specs/spots.md). An
invisible private spot can therefore block another user from creating the same
named location.

**Product decision needed:** retain canonical global identity or scope uniqueness
to the owner. Investigate the intended sharing model before changing data,
permissions, tests or the specification. Existing code is not evidence that the
product concern was rejected.

### 4. Confirm manual-session merge intent

The current surf-log specification and implementation agree: automatic
enrichment occurs during Garmin import, while overlapping manual logs receive a
warning. The original finding also asked whether enrichment should ever apply
to manual create/edit/conversion flows.

**Product decision needed:** explicitly retain the current scope or propose that
extension separately. Correcting the description of current code is not evidence
that the broader product question was decided.

### 5. Ordinary dependency maintenance

The dependency refresh is integrated in
[PR #76](https://github.com/PhilippWuerfel/surf-analytics/pull/76).
Python 3.14, PostgreSQL 18 and Redis 8 are the accepted runtime targets, not
pending migrations; see the [production platform decision](../decisions/production-platform.md).
Dependabot update jobs recovered, including
[run 36377575841](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/36377575841).
This does not establish current image security or production exposure.

Dependabot covers uv, npm, Docker, Compose and Actions. Vendor URL/checksum pins,
pre-commit revisions and cross-file tool/image consistency still require manual
review. Grouping future updates is optional maintenance, not an automatic-merge
policy. Prototype alert cleanup remains a separate maintenance/retirement
decision; application closeout does not authorize dismissing those alerts.

## Non-Goals

- Treat previously proposed work as approved implementation.
- Repeat active hardening work or reopen the completed dependency refresh.
- Add dependencies, platforms or policy automation without discussion.
- Perform an exhaustive application security audit or infer VPS state from CI.

## Completion Criteria

- [ ] Each remaining decision is accepted, revised, assigned elsewhere or rejected
  with a reason.
- [ ] Any accepted implementation has focused verification and its durable
  contract or rationale in the canonical documentation.
- [ ] The documented clean-checkout onboarding path has been exercised, or that
  verification has been explicitly assigned elsewhere.
- [ ] No unresolved work remains only in this plan before deleting it under the
  [plan lifecycle](README.md#lifecycle).
