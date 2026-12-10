# AGENTS.md

Surf Analytics is a small, early-stage Django application for surf sessions,
conditions, and spot recommendations, maintained by one owner with no legacy
compatibility requirement. This file holds only what the code does not show;
prefer enforcing a rule with tooling, and delete a line once it no longer
changes what an agent does.

## Ask First

- Take a destructive or irreversible action, or change production.
- Push to `main` or merge a pull request.
- Add or replace a dependency, integration, permission, or credential.
- Change a public interface, persisted data, protocol, or configuration in a
  way that may require compatibility or migration work.
- Change behavior or boundaries in a way that conflicts with a specification,
  `docs/architecture.md`, or an accepted decision.
- Depart from a merged plan.
- Remove or relocate a significant UI component.
- Add an application or service, or make a large architecture change.

## Working Preferences

- Do not add `Co-authored-by` trailers to commits.
- Agreed steps and owner-provided conditions are constraints. A concern is not
  permission to redesign the agreed approach; raise it first.
- Do not invent scale, users, availability needs, or future requirements: no
  speculative workarounds, rollback automation, or configurability.
- Assess security findings against code and configuration; scanner severity
  alone does not justify work. Avoid broad audits without a concrete reason.
- Match test scope to risk. Never weaken or skip checks, or rerun them until
  they pass; an unrun required check is missing evidence, not a pass.
- Consider property-based tests when a rule must hold across many inputs or
  operation sequences and violations can be checked reliably. Use example-based
  tests for specific scenarios and known regressions.
- Update the governing specification, architecture section, or decision in the
  same pull request as the behavior.
- Give each pull request its own branch from freshly fetched `origin/main`, or
  from the branch of the pull request it depends on while that one is in
  review. Once that one merges, run
  `git rebase --onto origin/main <its branch>` and change the base of the
  pull request to `main`. Use the primary checkout when no other work is in
  progress; when work runs in parallel, each branch gets its own
  `.worktrees/<branch>/`, with any `/` in the branch name replaced by `-`.
  Never switch the branch of a checkout another agent uses.
- In a worktree, start its own services and data with the project's worktree
  setup, run all checks there, and run the worktree teardown before removing
  it.
- Write shared documentation in English.

## Commands

`make check` (lint, format, fast tests) · `make typecheck` · `make test-postgres`
· `make assets` · `make up` / `make smoke`. Single test:
`cd services/surfhub && uv run pytest path/to/test.py::TestClass::test_name`.
Worktree setup: `scripts/worktree-setup.sh [--restore DUMP]` (DUMP from the
primary checkout's `data/db`); teardown: `scripts/worktree-teardown.sh`.
See the `Makefile` for the rest.

## Invariants The Code Does Not Show

- Store metric units and true-UTC timestamps; convert only through
  `surfhub/units.py`. Convert local ingestion times with `get_spot_timezone(spot)`
  before saving, and never call `timezone.make_aware()` without an explicit zone.
- Render spot and session detail times in the spot timezone; render list-view
  times in UTC with an explicit label.
- Never edit collected `services/surfhub/static/`; sources live in
  `theme/static_src/`. `theme/static_src/vendor/` changes only through
  `scripts/fetch-vendor-js.sh` and its checksum manifest.
- New UI primitives are Cotton components in `templates/cotton/ui/`. The
  remaining `templates/components/` includes are deliberate HTMX and
  spot-domain partials, not a second primitive library; do not add primitives
  there.
- Chart colors come from the `WC.*` globals in
  `theme/static_src/js/chart-colors.js`, not from literals in chart code.
- Live-provider smoke tests carry both `integration` and `live_provider` and run
  only with `--run-live-providers` (`make test-live-providers`), deliberately
  for adapter or relevant dependency changes. Provider failures must fail them.
  Application tests mock the HTTP boundary, not parsing or persistence.
- Production refuses to start without required secrets; keep the HTTPS/HSTS
  boundary. Sentry stays optional with PII, request bodies, local variables, and
  log capture off unless a reviewed need exists.

## Read When Relevant

- Changing product or domain behavior: `docs/specs/README.md`, then the topic.
- Changing architecture or a boundary: `docs/architecture.md` and
  `docs/decisions/README.md`.
- Deployment, backup, or restore: `docs/production-deployment-guide.md` and
  `scripts/BACKUP.md`.
- Ongoing multi-step work: `docs/plans/README.md`.
- Repeatable procedures: `.agents/skills/README.md`.

## Knowledge Ownership

Specifications hold behavior that must stay true, decisions hold the rationale
for non-obvious choices someone might reopen, architecture holds the current
system shape, plans or issues hold upcoming work, and Git holds history. Keep
each concept in one place, and delete completed plans and obsolete decisions.

Shared files come from the Copier template named in `.copier-answers.yml`.
Make generally useful improvements there and pull them in with
`uvx copier update`; local edits are kept, and edits that overlap a
template change show up as conflict markers.
