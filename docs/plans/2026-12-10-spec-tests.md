# Guarding Tests For Specifications

**Date:** 2026-12-10

## Outcome

Every behavior rule in `docs/specs/` names the test that fails if the rule
breaks, as `docs/specs/README.md` requires. Rules without a test have one
added, unless they only restate what the code obviously does, in which case
they are removed.

## Context

The agent-workflow update in #171 added the rule "Name the test that guards
each behavior. Behavior without a guarding test does not belong in a
specification" and a `Test:` line to `docs/specs/_template.md`. None of the
four specifications names a test yet:

| Specification | Rules | Last reviewed |
|---|---|---|
| `accounts.md` | 5 | 2026-09-04 |
| `spots.md` | 8 | 2026-11-11 |
| `surf-logs.md` | 9 | 2026-11-12 |
| `conditions-and-recommendations.md` | 10 | 2026-09-04 |

Some rules already have tests, for example `surf/tests/test_spot_owner_uniqueness.py`
and `surf/tests/test_session_overlap_views.py`; most of the older tests sit in
`surf/tests/test_existing.py` and `users/tests.py`.

Agreed with the owner on 2026-12-10:

- A rule without a test gets a focused test once its behavior is confirmed.
- A rule that only restates obvious code is removed instead.
- If a rule contradicts code or tests, the change reproduces it, files an
  issue, leaves the rule as it is, and asks the owner. A spec change never
  changes application behavior.

## Non-Goals

- Changing application behavior or fixing bugs found along the way; they
  become issues.
- New rules or new specifications.
- Moving or reorganizing existing tests beyond what a reference needs.
- An automated check for `Test:` references; the `review-change` and
  `documentation-review` skills cover it (owner, 2026-12-10).

## Risks

- `surf-logs.md` and `conditions-and-recommendations.md` have long rules that
  combine several behaviors and may need several tests each. If one of these
  changes outgrows one reviewable pull request, the plan is edited to split it
  per section, as the plan lifecycle describes.
- A test written after the fact can pass without guarding the rule. Each new
  test is checked by breaking the behavior locally and seeing it fail.

## Changes

<!-- One section per change, in order. The pull request of a change removes
its section. -->

### spec-tests-1: Guarding tests for accounts

**Depends on:** none

| Acceptance criterion | Check |
|---|---|
| Every rule in `accounts.md` ends with a `Test:` reference to an existing test, or is removed as obvious from code | review of the diff; `uv run pytest <each referenced test>` passes |
| Each newly added test fails when its rule is broken | local temporary break of the behavior, failure output in the pull request |
| Contradictions found are filed as issues and listed in the pull request | issue links under Not Verified |
| No regression | `make check` |

**Docs impact:** `docs/specs/accounts.md`: `Test:` references added to the
existing rules, obvious rules removed, `Last reviewed` updated. No new
sentences. Checked against `docs/decisions/authentication.md`.

**Open questions:**

- none

### spec-tests-2: Guarding tests for spots

**Depends on:** none

| Acceptance criterion | Check |
|---|---|
| Every rule in `spots.md` ends with a `Test:` reference to an existing test, or is removed as obvious from code | review of the diff; `uv run pytest <each referenced test>` passes |
| Each newly added test fails when its rule is broken | local temporary break of the behavior, failure output in the pull request |
| Contradictions found are filed as issues and listed in the pull request | issue links under Not Verified |
| No regression | `make check` |

**Docs impact:** `docs/specs/spots.md`: `Test:` references added to the
existing rules, obvious rules removed, `Last reviewed` updated. No new
sentences. Checked against `docs/decisions/domain-data-model.md` and
`docs/decisions/recommendation-scoring.md`.

**Open questions:**

- none

### spec-tests-3: Guarding tests for surf logs

**Depends on:** none

| Acceptance criterion | Check |
|---|---|
| Every rule in `surf-logs.md` ends with a `Test:` reference to an existing test, or is removed as obvious from code | review of the diff; `uv run pytest <each referenced test>` passes |
| Each newly added test fails when its rule is broken | local temporary break of the behavior, failure output in the pull request |
| Contradictions found are filed as issues and listed in the pull request | issue links under Not Verified |
| No regression | `make check`, `make test-postgres` |

**Docs impact:** `docs/specs/surf-logs.md`: `Test:` references added to the
existing rules, obvious rules removed, `Last reviewed` updated. No new
sentences. Checked against `docs/decisions/domain-data-model.md` and
`docs/decisions/data-conventions.md`.

**Open questions:**

- none

### spec-tests-4: Guarding tests for conditions and recommendations

**Depends on:** none

| Acceptance criterion | Check |
|---|---|
| Every rule in `conditions-and-recommendations.md` ends with a `Test:` reference to an existing test, or is removed as obvious from code | review of the diff; `uv run pytest <each referenced test>` passes |
| Each newly added test fails when its rule is broken | local temporary break of the behavior, failure output in the pull request |
| Contradictions found are filed as issues and listed in the pull request | issue links under Not Verified |
| No regression | `make check`, `make test-postgres` |

**Docs impact:** `docs/specs/conditions-and-recommendations.md`: `Test:`
references added to the existing rules, obvious rules removed,
`Last reviewed` updated. No new sentences. Checked against
`docs/decisions/data-conventions.md`, `docs/decisions/weather-data.md`, and
`docs/decisions/recommendation-scoring.md`.

**Open questions:**

- none
