# Known Typing and UI Issues Follow-up

**Date:** 2026-10-02
**Status:** Proposed; documentation requested, implementation not started
**Planning reference:** `33442c4` on `docs/dependency-closeout-plan-2026-10-02`

## Outcome

Resolve the eight retained typing/UI observations in separate, focused work
without extending the dependency-refresh branch. Preserve each observation's
source, confirm whether it still applies, and verify fixes at the affected
boundary. A historical observation is not automatically a current defect.

## Context And Evidence

| ID | Observation | Evidence and current limit |
|---|---|---|
| T1 | Failing mypy baseline | [PR #47](https://github.com/PhilippWuerfel/surf-analytics/pull/47) recorded 274 diagnostics before the typing-tool update and 275 after it (two new User-model diagnostics, one resolved). The owner accepted that tool-only change, not a passing typecheck. No fresh count was taken for this plan. |
| U1 | Imperial tide labels without matching value conversion | Recorded in the [September dependency plan at PR #43](https://github.com/PhilippWuerfel/surf-analytics/blob/d78bfb3/docs/plans/2026-09-07-dependency-refresh.md). Not reproduced during this planning task. |
| U2 | Manual-session duration display | Recorded in the same September plan. The retained observation lacks an exact input/output example; reproduce before choosing a fix. |
| U3 | Favicon HTTP 404 | Recorded in the same September plan. Current asset serving was not exercised for this plan. |
| U4 | Mobile password button overlaps fixed navigation | [PR #52](https://github.com/PhilippWuerfel/surf-analytics/pull/52) observed an 8px overlap at 390×844 on both compared revisions. Not a newly observed CSS-update regression. |
| U5 | Forecast stays narrow after mobile-to-desktop resize | PR #52 observed this on both revisions, using mobile 390×844 and desktop 1440×900. Reproduce on the eventual implementation base. |
| U6 | Long account email overflows/clips in menu | PR #52 observed this with a synthetic account on both revisions. Reproduce both account menus. |
| U7 | Country validation error missing from spot form | The 2026-10-02 local HTTP/form smoke confirmed invalid-country non-persistence but no visible country error. `spot_create.html` renders the country widget without `form.country.errors`; this omission is still present at the planning reference. |

The October smoke evidence remains ignored under
`data/dependency-closeout-2026-10-02/runtime/`; do not publish its credentials or
raw private artifacts. Durable observations needed for this work are listed
above, so this plan does not depend on retaining the dependency-closeout plan.

## Scope And Non-Goals

- Cover all eight items above; no fixes or fresh runtime/browser/typecheck runs
  are part of creating this plan.
- Implement later on dedicated task branches from then-current reviewed `main`,
  not as extra changes in the dependency refresh. Agree the selected work before
  starting; this plan is not implementation or deployment approval.
- Keep metric storage and UTC timestamps unchanged. Follow the
  [account preferences](../specs/accounts.md), [surf logs](../specs/surf-logs.md),
  [web rules](../agent-rules/web.md) and [testing rules](../agent-rules/testing.md).
- No dependency refresh, HTMX migration, design-system rewrite, new test
  infrastructure or automatic typecheck CI gate. No weakening checks to get a
  green result.
- [PR35 button work](2026-09-05-pr35-button-context-closeout.md),
  [PR36 midnight/DST charts](2026-09-05-pr36-chart-midnight-closeout.md), the
  [HTMX 2 proposal](2026-10-02-htmx-2-upgrade.md) and PR61 tide-data validation
  remain separate. Coordinate overlapping files; do not duplicate their work
  or modify their existing worktrees.
- Prototype alerts and native-library/security follow-up are not typing/UI
  defects and are not added to this plan.

## Work

### 1. Confirm the selected issue before editing

For each implementation batch, record the base revision and reproduce only its
selected issues using synthetic local data. Start with U7, U1 and U2 (missing
feedback or incorrect presentation), then U4–U6 and U3. T1 is an independent
batch and must not block the UI fixes.

If an observation no longer reproduces, record the checked behavior and revision
and close it without speculative changes. If expected behavior is unclear,
show the concrete example to the owner before implementing. Do not repeat a
whole-application browser audit for each issue.

### 2. U7 — Show country validation errors

- Inspect `services/surfhub/surf/templates/surf/spot_create.html`, `surf/forms.py`
  and the field renderer on the selected base (service-local paths). The
  Basecoat/Cotton integration uses `templates/cotton/ui/field.html` and retires
  `templates/components/form_field.html`; confirm whether U7 still reproduces
  before changing either implementation. Render country errors using existing
  form conventions while preserving the searchable country widget and values.
- Add a regression case submitting an invalid country: validation must remain
  server-side, no spot may be created, and a visible field error must be returned.
  Keep a valid-country save/ownership case alongside it.
- Verify the error in the browser and keyboard flow at mobile/desktop widths.
  No form redesign or weaker country validation is needed.

### 3. U1 — Keep tide values and displayed units consistent

- Trace `surf/services/forecast.py`, `surf/schemas.py`, `surfhub/units.py`,
  `theme/static_src/js/conditions-viz.js` and
  `surf/templates/surf/includes/conditions_viz.html` under `services/surfhub/`.
  Check interpolated values, high/low labels and any hourly fallback separately.
- Reproduce with known synthetic heights under metric and imperial preferences.
  Apply the existing conversion at the presentation boundary exactly once;
  keep stored tide values and scoring inputs metric.
- Regression checks: 1 metre displays as approximately 3.28 feet under imperial
  preferences and remains 1 metre under metric preferences, with appropriate
  display rounding. Include a negative height and missing-data behavior.
- Verify the actual tide labels/slider after changing preferences. No AVISO
  download, real FES extraction or provider call is required for unit conversion.

### 4. U2 — Display a manual session's saved duration

- Reproduce a manual session with a known duration, for example 90 minutes.
  Inspect `surf/forms.py`, `surf/models.py`, the session create/edit/detail/list
  templates and their view context under `services/surfhub/`.
- Determine whether the problem is input parsing, persistence or rendering;
  compare the submitted duration, saved `elapsed_time` and visible output.
  In particular, check whether a manual session's duration is hidden with
  tracking-only fields. Do not infer the cause from the old report alone.
- Fix the confirmed boundary. Verify create, edit and redisplay, a missing
  optional duration, and an imported/tracked session. Preserve current input
  conventions, ownership and Garmin merge behavior.
- Keep this separate from PR36's chart-highlight endpoint/DST calculations.

### 5. U4 — Keep the mobile password action above navigation

- Reproduce the reported button on the settings/password flow at 390×844.
  Inspect `templates/user_settings.html`, `templates/registration/`,
  `templates/base.html` and the existing layout styles under `services/surfhub/`.
- Correct the confirmed content clearance or scroll layout around the fixed
  bottom navigation. Do not remove or relocate navigation or other significant
  UI components without discussing that change first.
- Verify the last action remains fully visible and clickable/tappable after
  scrolling, including keyboard focus and validation errors. Check 1440×900
  as well to ensure desktop spacing is not inadvertently changed.

### 6. U5 — Resize the existing forecast visualization

- Load the forecast at 390×844, then resize to 1440×900 without reloading; also
  reverse the transition. Identify the affected chart/container before editing.
- Inspect `theme/static_src/js/conditions-viz.js`, `condition-charts.js` and
  their template containers under `services/surfhub/`. Update the existing sizing
  path to react to actual container-size changes, only if that is the confirmed
  cause. Preserve selected time, pointer alignment and HTMX reinitialization.
- Verify container fit, labels and pointer/slider behavior after both resize
  directions and one partial-content replacement. Avoid duplicate listeners or
  observers. Coordinate with PR36; do not redo its civil-day geometry changes.

### 7. U6 — Contain long account labels

- Use a synthetic long email with no first name. Check the desktop dropdown and
  mobile Account menu in `services/surfhub/templates/base.html`.
- Apply a consistent wrap or accessible truncation treatment within the existing
  menu. Do not hide account identity or redesign the menu; discuss any choice
  that makes the full address inaccessible.
- Verify no horizontal overflow/clipping, usable menu actions and keyboard
  access at both widths. Include short-email and first-name cases.

### 8. U3 — Serve an intentional favicon

- Confirm the actual failing icon request and inspect the base template and
  static-asset source layout. Reuse an existing suitable project asset; if none
  exists, agree the icon with the owner instead of inventing new branding.
- Reference the selected asset through Django's static handling. Add a root
  favicon route only if the inspected browser/request behavior needs one.
- Verify the declared icon returns HTTP 200 with an appropriate content type in
  production-style static serving, and the browser displays it without the
  observed 404. Do not add a PWA/service worker or unrelated icon bundle.

### 9. T1 — Resolve the typing baseline in focused batches

- Run `make typecheck` once on the implementation base with the declared locked
  toolchain. It runs service mypy over `surf/ weather/ users/ surfhub/`; the old
  274/275 counts are historical, not the expected current baseline.
- Inspect the active configuration in `services/surfhub/pyproject.toml` and
  distinguish application annotation errors from Django/stub limitations.
  Group the actual diagnostics by cause; select the smallest useful batch and
  discuss any plugin/configuration or dependency change before making it.
- Correct annotations and genuine contract mismatches without broad `Any`,
  blanket ignores, exclusions or disabling diagnostics. Cover any runtime
  behavior change with a focused regression test; do not refactor unrelated code.
- Run `make typecheck` after each coherent batch and record remaining categories.
  Completion means the declared command passes. If an external stub limitation
  blocks it, retain the specific diagnostic and obtain an explicit separate
  disposition; do not call the typing cleanup complete or green.

## Verification And Handoff

- Use the focused regression checks for the changed boundary, then
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 make check` for
  each implementation batch. Live-provider tests are unnecessary for these
  local presentation/typing fixes unless the agreed scope changes.
- For template/JS/CSS changes, run `make assets` and use the existing
  [browser workflow](../../.agents/skills/playwright-cli/SKILL.md). Reuse one local
  synthetic setup; verify affected behavior at 390×844 and 1440×900 rather than
  repeatedly testing unrelated pages. Record limitations honestly.
- Verify favicon production asset serving in the existing production build/smoke
  path when implementing U3. Do not start a new deployment or scanner project.
- Record each item's outcome, relevant revision and actual checks here while
  work remains. Keep private screenshots/logs ignored and secrets out of reports.
- Obtain the normal commit/publication approvals for each batch. Remove this
  plan and its index row when all items have an explicit outcome and completed
  fixes are integrated; Git/PRs retain the implementation history.

## Completion Criteria

For historical observations, an outcome may be a verified fix or a documented
non-reproduction on the chosen base. Deferral needs an explicit owner decision
and retained destination, not a silent checked box.

- [ ] T1: `make typecheck` passes, or a specific remaining blocker is separately assigned by owner decision.
- [ ] U1: Tide display values match metric/imperial labels without changing stored/scoring units.
- [ ] U2: Manual-session duration is saved and displayed consistently.
- [ ] U3: The intended favicon is served and displayed without the reported 404.
- [ ] U4: The mobile password action is not covered by fixed navigation.
- [ ] U5: Forecast visualization adapts to container resizing without reload.
- [ ] U6: Long account labels fit and remain accessible in both menus.
- [ ] U7: Invalid country input produces visible feedback and creates no spot.
- [ ] Relevant checks and browser observations are recorded; unrelated plans remain separate.
