# PR 3 - Deterministic Smoke Fixture and E2E Workflow

**Branch:** `test-infra/deterministic-smoke-fixture`
**Base:** `main` after PR 2
**Source material:** seed/E2E portions of `b74d4d5` and the seed rework committed on
`backup/hardening-impl-wip-2026-09-01` (`seed_dev_data.py`, `test_seed_dev_data.py`)

Treat the backup seed rework as a design sketch, not a landing candidate. It still deletes all
sessions, checks, preferences, and owned spots of the selected user, silently reuses foreign-owned
spots on name/coordinate collisions, and keys rows on the current clock. Its tests encode some of
these behaviors and must not be adopted blindly.

## Goal

Create a safe, repeatable development fixture that supports meaningful browser smoke tests without modifying unrelated data.

## Fixture Contract

- The default account is explicitly reserved for development automation.
- The fixture owns one or more records through an unambiguous, stable identity.
- Running the command repeatedly at different times produces the same bounded logical dataset.
- Cleanup targets only records owned by this fixture contract.
- Existing users, spots, sessions, checks, preferences, and provider weather outside that contract are preserved.
- Natural-key collisions with foreign data fail clearly; they are never silently reused or reassigned.
- The command remains local-development tooling and must not run implicitly in production.

## Identity Strategy

Choose and document one strategy before implementation:

1. A dedicated smoke user plus fixture-owned private spots identified by stable constants and ownership.
2. An explicit fixture marker field, only if adding schema is justified beyond this command.

The recommended early-stage approach is option 1 without a schema change:

- Reserve `smoke-test@surfhub.local`.
- Require fixture spots to be owned by that account.
- Use stable names and coordinates that are clearly synthetic.
- Abort on a matching name/coordinate owned by another user.
- Reject `--email` when it identifies an existing non-fixture account, or remove the option entirely.

## Time Determinism

- Derive the fixture from one explicit reference instant.
- Allow a documented `--reference-time` value or use a fixed default appropriate for local screenshots.
- Delete and recreate only fixture-owned sessions, checks, preferences, and seed-source weather inside one transaction.
- Never use changing datetimes as `update_or_create` identity without first removing the previous fixture set.
- Keep record counts exact and asserted in tests.
- Ensure forecast and historical observations cover the times of seeded sessions and spot checks.

## Coverage Dataset

The fixture should exercise, at minimum:

- A visible favorite spot.
- Multiple sessions with different ratings and wave-size buckets.
- At least one favorite session.
- At least one tracked session with representative tracking metrics.
- Multiple spot checks.
- Weather observations aligned with all sessions and checks.
- Current/future hourly weather sufficient for forecast views.
- Enough history for Insights charts to show sessions, checks, favorites, and multiple condition buckets.
- Stable absolute dates or a capture-time normalization strategy.

Prefer the smallest dataset that satisfies those states; do not recreate realistic production volume.

## Command Behavior

- Wrap the complete mutation in `transaction.atomic`.
- Print exactly what fixture identity was created or reset.
- Fail before deleting anything if ownership or environment preconditions are not met.
- Do not delete arbitrary data based only on the selected email.
- Do not retain provider weather that can override deterministic seed weather in tested views.
- Document whether the command requires an empty local database; the preferred contract should not require one.

## Required Tests

- Creates the expected private fixture and exact row counts.
- Running twice with the same reference time is idempotent.
- Running again with a different wall-clock time retains the same logical rows/counts.
- Preserves unrelated records belonging to the fixture user.
- Preserves all records belonging to another user.
- Fails safely on private and public foreign spot collisions.
- Does not partially delete data when a collision or validation error occurs.
- Replaces stale seed-source weather on fixture spots.
- Does not delete non-seed provider weather on unrelated spots.
- Password/account state is correct for browser login.
- Fixture data satisfies the minimum Insights/session/spot-check coverage assertions.

## E2E Skill

- Add or refine `.agents/skills/e2e-smoke-test/SKILL.md` after the fixture contract is stable.
- Trigger automatically only for explicit browser, E2E, smoke-test, user-flow, or interaction verification requests.
- Do not trigger solely for `test the changes`, `verify nothing broke`, or `make sure it works` without browser context.
- Determine affected URLs from the diff, then test the smallest relevant flow set.
- Ask before starting containers, migrating, seeding, or creating additional domain data unless the user explicitly requested full E2E setup.
- Store screenshots, logs, and reports only in the gitignored artifact directory.
- Report exact routes, interactions, observed errors, and artifact paths.

## Expected Files

- `services/surfhub/surf/management/commands/seed_dev_data.py`
- `services/surfhub/surf/tests/test_seed_dev_data.py`
- `Makefile`
- `README.md`
- `AGENTS.md`
- `.agents/skills/e2e-smoke-test/SKILL.md`
- focused E2E references only where repository-specific
- `docs/DECISIONS.md` if the fixture contract remains architecture-significant

## Verification

- Run the seed test module.
- Run the command twice at different reference times against a disposable development database and compare counts.
- Verify unrelated data remains unchanged.
- Run the targeted authenticated browser smoke flow on desktop and mobile sizes.
- Run `make check`.

## Acceptance Criteria

- The seed command cannot delete or mutate unrelated user data.
- Cross-user spot collisions fail before mutation.
- Repeated execution across time is deterministic and bounded.
- The fixture exercises meaningful analytics and UI states.
- E2E triggering is narrow and side effects are explicit.
- No visual baseline images are included in this PR.
