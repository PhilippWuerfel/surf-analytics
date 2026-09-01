# Execution Runbook

## Purpose

Provide a safe sequence for extracting accepted work from `hardening-impl` without losing current uncommitted work or carrying accidental changes into the new pull requests.

This document is procedural planning. Do not execute it until the initiative is approved.

## 1. Preserve the Source State

Completed on 2026-09-01:

- All former uncommitted work on `hardening-impl` is committed and pushed on
  `backup/hardening-impl-wip-2026-09-01` (commit `8cf9e13`).
- The `hardening-impl` branch itself is unchanged at `e49187e`; its local working tree is clean.
- Retrieve the snapshot on another machine with
  `git fetch origin && git switch --track origin/backup/hardening-impl-wip-2026-09-01`.
- Do not use destructive reset or checkout commands against the source branches.
- Keep binary baselines in the snapshot only as evidence; they are not approved output.

## 2. Refresh the Base

- Fetch remote state only with approval if network access is required.
- Confirm the intended PR base and merge-base before creating each branch.
- Start independent branches from the latest accepted `main`.
- Start PR 3 only after PR 2 is merged.
- Start PR 4 only after PR 3 is merged.

## 3. Port Deliberately

- Use the old commits and working tree as references, not as unquestioned truth.
- Prefer manually applying the scoped diff when a source commit mixes concerns or depends on excluded files.
- Cherry-pick only a commit that already matches one target PR and has no hidden dependency on excluded work.
- Inspect `git diff --stat`, `git diff`, staged changes, and untracked files before every commit.
- Never include a baseline image merely because the capture command modified it.

## 4. Pull Request Loop

For each planned PR:

1. Restate goal, scope, out-of-scope items, and acceptance criteria from its plan.
2. Reproduce the relevant bug or failing condition where feasible.
3. Implement the smallest correct change.
4. Add focused regression tests.
5. Run the closest verification during implementation.
6. Run the required final project checks.
7. Inspect the complete branch diff and untracked state.
8. Run a fresh-context pre-land review focused on correctness, security, data integrity, scope, and test gaps.
9. Resolve substantive findings and rerun verification.
10. Update the PR description with commands, results, screenshots where applicable, and intentional exclusions.

## 5. Parallel Work Rules

- Read-heavy exploration and documentation research may run concurrently through subagents.
- Independent PRs 1, 2, 5, and 6 may be implemented in separate worktrees.
- PRs 3 and 4 must respect their merge dependency.
- Do not let multiple agents edit the same checkout or branch concurrently.
- Give write-capable agents isolated worktrees and narrowly scoped acceptance criteria.
- Use a separate reviewer context rather than asking the implementing context to grade itself.

## 6. Removal and Exclusion Checklist

The following are intentionally not transferred unless a later explicit decision reverses this:

- `docs/plans/2026_06_13-hardening/` as one broad initiative.
- `docs/agent-setup-audit.md`.
- `docs/agent-workflows/review.md` after the review skill becomes canonical.
- Copied generic Playwright references without project-specific value.
- Current dirty baseline image updates.
- Any seed behavior that deletes arbitrary records by user email.
- Any seed behavior that borrows a foreign-owned spot.
- Any claim that all agent clients automatically load the same files without adapters.
- Any production `uv run` command that can synchronize dependencies.

Removing these items means omitting them from the clean target branches. Do not delete them destructively from the source branch while it is still the recovery reference.

## 7. Completion Tracking

Update the table in `00-overview.md` as each PR moves through:

- Proposed
- In progress
- In review
- Merged
- Cancelled

Record the final PR link and merge commit. When every row is merged or cancelled:

- Confirm no accepted source change remains only on `hardening-impl`.
- Confirm all temporary artifact directories remain gitignored.
- Move this plan directory to `docs/archive/`.
- Delete local/remote source branches only after explicit maintainer approval.

## Final Verification

- `main` contains only the accepted scoped changes.
- `make check` passes on final `main`.
- `make smoke` passes after production/runtime changes.
- The production package inspection remains clean.
- Agent discovery checks pass for available supported clients.
- Seed idempotency passes across reference-time changes.
- Visual comparison is stable on two clean runs.
- Desktop and mobile smoke checks pass for both UI fixes.
