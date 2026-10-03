# PR 36 Chart Midnight Closeout

**Date:** 2026-09-05
**Status:** Published PR conflicts; local implementation exists, integration pending after [PR 35](2026-09-05-pr35-button-context-closeout.md)

Local `.worktrees/pr36-charts/` contains uncommitted implementation and a dated
verification record. Inspect and preserve that work before following the steps
below; the published PR does not yet contain that candidate.

## Outcome

Condition charts use one 0-to-24 spot-local civil-day coordinate system, and
session highlights remain aligned and clipped correctly across midnight and
spring-forward transitions. Fall-back intervals use a defined approximation when
the repeated local hour cannot be represented on that axis.

## Context

Current backend highlights can end at hour 24, while chart geometry maps hour 23
to the right edge. PR 36 fixes that mismatch across chart elements, but its
session endpoint calculation still adds elapsed hours to a local wall-clock
number. That produces incorrect endpoints when the spot timezone changes offset
during a session.

The PR also contains defensive malformed-input behavior and test-only SVG markup
that are not needed for the server-generated chart data contract.

## Scope

- Start from the latest `main` after PR 35 is merged.
- Use one 0-to-24 coordinate helper for chart points, ticks, daylight, markers,
  intervals, cursors, and pointer inversion.
- Calculate a session's end as an absolute instant, convert it to the spot
  timezone, and clip it to the rendered local day.
- Add dependency-free JavaScript geometry tests and focused Python midnight/DST
  tests to the normal check path.
- Validate the affected chart at desktop and mobile widths.

## Non-Goals

- A chart library, DOM testing dependency, or frontend framework change.
- General malformed-data validation for server-generated highlight geometry.
- Test-only SVG attributes or wrapper elements when natural output can be
  asserted.
- Multi-day chart rendering or representation of both occurrences of a repeated
  fall-back clock hour.
- Chart redesign or unrelated JavaScript cleanup.

## Work

1. Merge the latest `main` into `fix/chart-midnight-highlights` locally. Resolve
   the `Makefile` conflict by retaining all current targets and adding one
   dependency-free JavaScript test target to `check`.
   Verification: setup, asset, Python, Docker, and smoke targets from current
   `main` remain present. Any CI Node pin must match the current Docker
   CSS-builder version.

2. Keep a shared `dayHourToX` helper and replace every chart `/23` coordinate
   mapping with the 0-to-24 domain. Keep pointer selection limited to available
   hourly samples 0 through 23.
   Verification: tests cover hours 0, 12, 23, and the hour-24 boundary, plus
   pointer inversion near both chart edges.

3. Compute the highlight endpoint from `entry.datetime + duration`, convert that
   instant to `spot_tz`, and use hour 24 when the endpoint falls after the
   rendered local date. If a same-day fall-back endpoint has an earlier wall-clock
   hour than its start, render a monotonic duration-based interval from the start
   as the explicit approximation rather than suppressing or reversing it.
   Verification: Python tests cover an ordinary session, a cross-midnight
   session, Europe/Lisbon spring-forward, and a short Europe/Lisbon fall-back
   session whose true local endpoint precedes its start hour.

4. Remove malformed-input parsing and production SVG attributes/wrappers added
   only to support tests. Retain existing safe behavior for reversed interval
   width without expanding the input contract.
   Verification: JavaScript tests assert observable generated geometry and the
   shared pure helper without adding a test dependency.

5. Keep one canonical JavaScript test command. Prefer the Makefile target used by
   `make check`; remove a duplicate package script if nothing else consumes it.
   Verification: the JavaScript suite runs directly with the repository's Node
   version and no install beyond existing project requirements.

6. Run focused and aggregate verification, then inspect the actual UI at narrow
   and desktop widths. Exercise 00:00, 12:00, 23:00, a 23:00-to-24:00 interval,
   and pointer dragging near both edges.
   Verification: focused Python and Node tests pass, `make check` passes, and the
   browser observations show aligned chart elements without clipping.

7. Review only the updated `main...HEAD` diff, then update PR 36 after explicit
   approval to push.
   Verification: `git diff --check main...HEAD` and a pre-land review show only
   civil-day geometry, endpoint calculation, tests, and check integration.

8. After explicit merge approval, merge PR 36 and verify remote `main` contains
   the reviewed result. Remove this completed plan and its index row as part of
   closeout.
   Verification: GitHub reports PR 36 merged and the new `main` tip contains its
   merge.

## Risks And Open Questions

- A fall-back day has a repeated clock hour that a one-day 0-to-24 chart cannot
  represent twice. Only an otherwise reversed interval uses elapsed duration as
  a monotonic visual approximation; exact fold representation remains out of
  scope.
- Moving hour 23 away from the right boundary is an intentional correction: the
  remaining chart width represents 23:00 through 24:00.

## Completion Criteria

- [ ] PR 36 applies cleanly to the latest `main` and preserves current Makefile
  behavior.
- [ ] All chart geometry uses the same 0-to-24 local-day domain.
- [ ] Session endpoints are correct across midnight and spring-forward, and the
  documented fall-back approximation is covered.
- [ ] No frontend test dependency or unrelated malformed-input feature is added.
- [ ] Focused Python/Node tests, `make check`, and desktop/mobile browser checks
  pass.
- [ ] Existing spot-timezone product and data-convention documentation remains
  accurate without duplication.
- [ ] PR 36 is merged from a baseline containing PRs 34 and 35.
