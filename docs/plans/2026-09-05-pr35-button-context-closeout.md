# PR 35 Button Context Closeout

**Date:** 2026-09-05
**Status:** Independently reviewed and tested; PR update approved, merge pending

## Execution Authorization

On 2026-09-12, the owner approved local implementation and testing of PR 35 and
PR 36 in parallel on separate main-based task branches, before finishing the
[dependency refresh](2026-09-07-dependency-refresh.md). This overrides the prior
dependency/PR-order gates for local work only. The owner subsequently approved
committing PR 35 and updating its existing PR branch after independent tests and
review. Merge to `main` remains unapproved. The dependency plan remains separate
unfinished work.

## Outcome

Shared button includes receive only their declared parameters, so page-level
template variables cannot add unintended icons, labels, titles, or accessible
names.

## Context

PR 35 correctly identifies Django include-context leakage, but explicit
`icon=""` arguments fix only selected callsites. The component still inherits
other generic names such as `title`. On the spot-create page, the page title can
therefore override the accessible name of visible action buttons.

The smallest structural fix is Django's existing `{% include ... only %}`
boundary. A custom template tag or component abstraction is unnecessary.

## Scope

- Start from the latest `main`.
- Add `only` to real button component includes and pass every value each button
  needs explicitly.
- Preserve all intentional button icons, labels, titles, links, HTMX attributes,
  Alpine handlers, types, IDs, classes, sizes, and disabled state.
- Add focused render-level regressions for hostile parent `icon` and `title`
  values.
- Update the component examples to demonstrate the isolated include contract.

## Non-Goals

- A custom inclusion tag, new component framework, or dependency.
- Explicit empty sentinels for every optional parameter.
- A source-code scanner that attempts to parse Django template syntax.
- Visual redesign, button relocation, or unrelated template cleanup.

## Work

1. Implement locally on `fix/pr35-button-closeout`, based on `main` at `ce054ff`.
   Do not import the old PR's explicit-empty-icon convention or scanner.
   Verification: the starting worktree was clean; the local candidate preserves
   main's 12-character password guidance. The starting original PR head was
   `96f9db6` on `fix/button-icon-context`.

2. Change each application include of `components/button.html` to use `only` and
   verify that all values consumed by that button are passed explicitly.
   Verification: inspect every button include found under the service template
   roots; do not count examples inside `button.html` as callsites.

3. Keep `button.html` defaults for genuinely optional parameters, but do not
   claim that `default` filters isolate inherited context.
   Verification: component examples render text, icon-and-text, icon-only, link,
   and submit buttons correctly.

4. Add behavior tests instead of the old PR's filesystem scanner, which is absent
   from this main-based branch. Cover an omitted icon and title under hostile
   parent context, an explicit icon-only button, the spot-create actions, login,
   explicit attributes, and the nested delete modal.
   Verification: `cd services/surfhub && uv run pytest surf/tests/test_button_component.py`.

5. Run the aggregate check and inspect one representative accessible rendering.
   Verification: `make check`; spot-create actions retain their visible names and
   the delete modal renders only its intended trash icon.

6. Commit the independently reviewed candidate and integrate the existing PR
   history without rewriting it. Resolve the superseded empty-icon convention
   and scanner in favor of the reviewed isolation changes; preserve current
   `main` and verify the resulting application tree matches the tested candidate.
   Verification: repeat `make check`, inspect `main...HEAD`, check whitespace,
   and confirm the previous PR head is an ancestor before the approved
   fast-forward push to `fix/button-icon-context`. Update the PR description to
   reflect the isolated contract and actual verification.

7. After explicit merge approval, merge PR 35 and verify remote `main` contains
   the reviewed result. Remove this completed plan and its index row as part of
   closeout. PR 36's eventual integration baseline must include PR 35; parallel
   local PR 36 implementation is already authorized and does not satisfy that
   integration checkpoint.
   Verification: GitHub reports PR 35 merged and the new `main` tip contains its
   merge.

## Local Verification — 2026-09-12

- All 49 actual button includes across 21 templates were inspected and changed
  to `only`, retaining their explicit arguments. Component runtime markup and
  defaults are unchanged; examples demonstrate the isolated contract, including
  submit buttons.
- Before template edits, the new focused tests produced **5 expected failures
  and 4 passes** on Python 3.13.15: login/modal icon leakage and spot-create
  title/accessible-name leakage were reproduced.
- Final worktree-local environment: Python **3.12.14**, Django **5.2.17**, installed
  with `cd services/surfhub && uv sync --locked --extra test --python 3.12.14`.
  A bounded setup attempt timed out downloading SciPy; the subsequent attached
  attempt completed. No manifests or lock files changed.
- `cd services/surfhub && DJANGO_SETTINGS_MODULE=surfhub.settings.testing uv run
  --locked pytest surf/tests/test_button_component.py`: **9 passed** on the final
  environment. The same candidate also passed on the initially selected Python
  3.13.15 environment.
- `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 make check`:
  lint and format checks passed; **540 tests passed, 6 integration tests
  deselected** on both Python 3.12.14 and the initial Python 3.13.15 environment.
- Representative Django renders under hostile parent context were inspected:
  spot-create Back/Cancel/Create retain their visible names without inherited
  `title` or `aria-label`; Back alone has its arrow icon. Modal Cancel has no
  icon and retains its Alpine handler; Delete is a submit button with the sole
  trash icon. Focused tests also preserve the modal form action and CSRF field.
- Local template diff and the new test file were reviewed; `git diff --check`
  passed. No scanner, empty-icon convention, or component abstraction was added.
- The Coordinator independently repeated
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 UV_PYTHON=3.12.14 make check`:
  lint/format passed and **540 tests passed, 6 integration tests deselected**.
  The complete candidate, including the new behavior tests, was independently
  reviewed with no outstanding findings.
- No browser, asset build, production-runtime test or external-service
  integration test was performed locally. Render-level verification was approved
  for this narrow correction. Remote checks must be verified for the updated PR
  head; local results are not evidence of a successful CI run.
- The Coordinator synchronizes the PR 35 index row as part of this update.
  This plan remains until the separately approved merge and closeout.

## Risks And Open Questions

- `only` intentionally removes ambient context. A missed explicit argument can
  change one button, so all callsites must be rendered or inspected before
  landing.
- This is a markup and accessibility correction, not a layout change. Broad
  cross-browser testing is unnecessary unless the representative render exposes
  a visual difference.

## Completion Criteria

- [x] Every real shared-button include has an explicit context boundary.
- [x] Parent `icon` and `title` variables cannot alter text-only buttons.
- [x] Intentional icon-only and delete buttons preserve accessible names.
- [x] No template-source scanner or new component abstraction is introduced.
- [x] Focused tests and `make check` pass.
- [ ] PR 35 is merged and the PR 36 integration baseline includes it.
- [x] No product specification or architecture update is needed because behavior
  remains within the existing UI contract.
