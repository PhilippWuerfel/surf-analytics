# PR 4 - Visual Regression Workflow

**Branch:** `test-infra/visual-regression`
**Base:** `main` after PR 3
**Source material:** visual portions of `b74d4d5`, `5006538`, and the script and baseline changes
committed on `backup/hardening-impl-wip-2026-09-01`

The backup branch's `visual_regression.py` fixture-selection change and its refreshed baselines are
reference evidence of intent and known capture problems, not merge candidates. Regenerate all
baselines from the finalized fixture contract.

## Goal

Add a deterministic, reviewable visual regression workflow whose screenshots reflect intentional UI states rather than database history, clock drift, or capture noise.

## Preconditions

- PR 3 has landed.
- The smoke fixture contract and exact expected counts are stable.
- Browser capture selects fixture records by exact stable identity.
- Dynamic dates/times are fixed, normalized, or intentionally masked.

## Script Requirements

- Every documented command must parse in the documented argument order.
- Shared options should live on the relevant subparser if examples place them after the subcommand.
- Spot discovery must use an exact normalized label or stable data attribute, not substring matching.
- Selected capture cases and viewports must be explicit in the report.
- Clear selected stale current/diff artifacts before a run.
- Distinguish these outcomes:
  - identical;
  - changed below review threshold;
  - changed above threshold;
  - missing baseline;
  - capture failure.
- Any non-zero change remains visible for human review even when below the failure threshold.
- Report direct paths to baseline, current, and diff artifacts.
- Return a non-zero status for capture failures and policy-defined regressions.
- Avoid hidden network dependencies and provider-weather races during capture.

## Threshold Policy

- Pixel percentage is a triage signal, not an approval decision.
- A small missing icon or clipped label can be below 0.2%; therefore non-zero differences must not be silently reported as identical.
- Keep one documented CI/pass threshold if automation needs it, while preserving a separate `changed-below-threshold` status.
- Baseline updates always require visual inspection.

## Baseline Policy

- Discard all currently modified baseline images as source material.
- Regenerate from a clean database populated only through the finalized fixture procedure.
- Capture desktop and mobile for each approved case.
- Do not update unaffected baselines to absorb rendering noise.
- For every changed baseline, record the intentional state or UI reason in the PR description.
- Reject captures that show missing session markers, empty Insights states, unexpected provider values, rolling dates, console errors, clipped content, layout instability, or loading placeholders.

## Baseline Cases

Review the current case list and retain only stable, valuable states:

- Login.
- Navigation/home.
- Spots list.
- Map.
- Plan page.
- Account settings.
- Session log.
- Spot detail forecast.
- Spot detail Insights.
- Spot detail log.

Each case must define authentication, fixture prerequisite, route, selected tab/state, viewport, wait condition, and expected dynamic elements.

## Skill Requirements

- Keep `.agents/skills/visual-regression-review/SKILL.md` focused on capture, comparison, human review, and explicit baseline approval.
- Do not let a generic `verify` request update baselines.
- Baseline writes must require explicit user intent.
- Comparison remains read-only with respect to approved baselines.
- Link to the fixture and browser skills rather than duplicating their procedures.

## Tests

- Parser tests for every documented command form.
- Case and viewport filtering tests.
- Exact fixture spot selection test.
- Missing-baseline behavior.
- Dimension-mismatch behavior.
- Identical-image behavior.
- Below-threshold and above-threshold classifications.
- Stale diff cleanup.
- Exit-status behavior.
- Report paths and selected-case metadata.

## Verification

- Run script unit tests.
- Seed a clean disposable database through PR 3's command.
- Capture every case at desktop and mobile sizes.
- Inspect console output and network failures.
- Review every baseline/current/diff triplet manually.
- Run the comparison twice and confirm identical results on the second clean run.
- Run `make check`.

## Acceptance Criteria

- Documented commands work exactly as written.
- Clean repeated captures produce no unexplained differences.
- Non-zero differences are never silently labelled identical.
- Stale artifacts cannot be mistaken for current output.
- Every committed baseline has a reviewed, meaningful fixture state.
- No baseline from the current dirty working tree is carried over without recapture.
