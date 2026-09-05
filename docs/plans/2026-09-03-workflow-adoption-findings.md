# Workflow Adoption: Follow-Up Findings

**Date:** 2026-09-03
**Status:** Proposed; review and prioritize before implementation

## Outcome

Resolve confirmed repository risks discovered while adopting the agent workflow,
and simplify current product documentation without mixing those changes into the
workflow migration.

## Context

These findings came from a documentation-focused inspection of repository
structure, commands, Compose configuration, CI, deployment scripts, settings,
and current docs. No application or operations code was changed. The review was
not a complete security or application-code audit.

The existing [hardening plan](2026-06-13-hardening.md) already owns
authentication, authorization, external timeout, correctness, dead-code, and
query-efficiency work. Do not duplicate those items here.

## Scope

### 1. Make post-deploy validation real and fail closed

**Evidence:** `scripts/post-deploy.sh` places `--deploy` on a new shell command
after `python manage.py check`. The deploy-specific Django check therefore never
runs. The same script converts migration, static collection, periodic-task, and
security-check failures into warnings, then reports deployment success.
`scripts/deploy-production.sh` also stops the running stack before building the
replacement and does not restore the previous release when startup fails.

**Why it matters:** A release can be marked healthy while its schema, static
assets, schedules, or security settings are not in the expected state.
Build or startup failure can also extend avoidable downtime until an operator
recovers the service.

**Proposed direction:**

- Keep `python manage.py check --deploy` as one command and make its expected
  warning policy explicit.
- Classify each post-deploy step as required or optional. Fail the deployment on
  required-state failures.
- Decide what recovery means after the new containers are already running:
  automatic rollback, documented operator intervention, or a forward-only fix.
- For this small deployment, prefer building and validating as much as possible
  before stopping the current stack; avoid adding a complex rollout platform
  unless its operational benefit is demonstrated.
- Add a safe script-level test or dry-run harness for command construction and
  exit propagation.

**Selected closeout:** Implement the minimum fail-closed behavior in
[the PR 34 closeout plan](2026-09-05-pr34-production-hardening-closeout.md).
Required setup and security checks report failure, recovery remains manual, and
the protected script is installed manually. The plan does not add rollback or
rollout infrastructure.

### 2. Separate continuous verification from production deployment

**Evidence:** `.github/workflows/deploy-production.yml` runs only for version
tags and manual dispatch, and its deploy job follows every successful workflow
run. Pull requests and ordinary branch pushes have no repository CI trigger.

**Why it matters:** The first remote check of a change can coincide with a
production release, while merge readiness depends on developer discipline.

**Proposed direction:** Run checks for pull requests and relevant branch pushes,
and gate deployment separately on version tags or an explicitly protected manual
environment. Reuse one check definition so local, review, and release paths do
not drift.

**Discussion:** Decide whether manual dispatch is allowed to deploy production
directly or should require an environment approval.

### 3. Restore SSH host verification

**Evidence:** the deploy workflow writes `StrictHostKeyChecking no` before SSH
operations.

**Why it matters:** Authentication of the deployment host is disabled, allowing
a network intermediary to impersonate it.

**Proposed direction:** Store the server host key or CA as a protected setting,
populate a dedicated `known_hosts`, and keep strict checking enabled. Document a
reviewed rotation procedure.

### 4. Define the authoritative test environments

**Evidence:** local `make test` uses `surfhub.settings.testing`, in-memory SQLite,
disabled migrations, and eager Celery. CI explicitly selects development
settings, PostgreSQL, Redis, and real migrations. `make ci` currently aliases the
local fast checks rather than the GitHub Actions environment. The adoption
check also ran locally on Python 3.14.7, while CI and the production image use
Python 3.12.

**Why it matters:** Both paths are useful, but their names and documentation can
imply equivalence and let database- or migration-specific failures appear only
at release time.

**Proposed direction:** Keep a fast local suite and define one reproducible
PostgreSQL/migration integration command for CI and pre-release use. Decide
whether local development should use the production Python minor or whether a
supported-version matrix is valuable. Document the boundary in `Makefile`,
`README.md`, and `testing.md` without forcing every local iteration through
containers.

### 5. Make onboarding commands environment-independent

**Evidence:** `README.md` installs root development tools with `uv sync --extra
dev` and then invokes `pre-commit install` directly without activating the uv
environment.

**Why it matters:** On a clean machine the executable may not be on `PATH`, even
though installation succeeded.

**Proposed direction:** Use `uv run pre-commit install` or explicitly document
environment activation. Verify the full setup from a clean checkout.

### 6. Reduce current product-document overlap

**Evidence:** The deleted `docs/SPEC.md` contained migration history, architecture,
task schedules, URL inventory, infrastructure, and CI/CD detail. `docs/ROADMAP.md`
keeps a long completed-work ledger alongside future priorities. These overlap
with architecture, decisions, Git history, and active plans. `README.md` also
says workers fetch forecasts hourly, while the periodic-task setup and spec say
every three hours.

**Why it matters:** Broad documents are costly to validate and make it unclear
which source owns current behavior versus history or intent.

**Documentation resolution:** Replace the monolithic specification with short
specifications for stable product and domain contracts. Keep system
shape in `architecture.md` and use code, tests, runbooks, and Git rather than
manually maintained field, route, task, UI, infrastructure, or history
inventories.

**Remaining discussion:**

- Evaluate the globally unique spot name and coordinates as a potential product
  bug. The current model, tests, and specification enforce global uniqueness,
  but an invisible private spot can thereby block another user from creating the
  same location. Decide whether spots are canonical shared records or uniqueness
  should include the owner.
- Reconcile forecast timing claims. `README.md` says workers fetch forecasts
  hourly, periodic-task configuration says every three hours, and the old
  specification's two-hour staleness threshold differs from the four-hour value
  in the forecast service.
- Confirm whether complementary sessions should ever merge outside Garmin
  import. The old specification described generic create, edit, and conversion
  triggers, while the current implementation warns for overlapping manual logs
  and performs automatic enrichment during Garmin import.
- Reduce the roadmap to current direction separately; that work is not required
  for the specification migration.

## Non-Goals

- Fix any finding as part of the workflow adoption.
- Repeat items already owned by the active hardening plan.
- Introduce dependencies, platforms, or policy automation before the need is
  discussed.
- Perform an exhaustive application security or correctness audit.

## Suggested Order

1. Fix post-deploy command execution and failure semantics.
2. Add non-deploying CI coverage and restore SSH host verification.
3. Align and document test environments.
4. Fix the clean-checkout setup command.
5. Resolve the remaining documentation discrepancies and simplify the roadmap.

## Completion Criteria

- [ ] Each finding is accepted, revised, moved to another owner, or rejected
  with a reason.
- [ ] Accepted operational changes have focused tests or safe dry-run evidence.
- [ ] Local and CI verification boundaries are explicit and reproducible.
- [ ] Current documentation has one owner per concept and no broken references.
