# PR 35 Button Context Closeout

**Date:** 2026-09-05
**Status:** Published PR updated and CI passed on 2026-09-12; merge/closeout pending after [dependency closeout](2026-10-02-dependency-closeout.md)

The execution record and updated implementation are in
[PR #35](https://github.com/PhilippWuerfel/surf-analytics/pull/35) at `f50a3f3`.
The steps below retain the acceptance criteria; reconcile them with that branch
instead of repeating the original implementation.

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

1. Merge the latest `main` into `fix/button-icon-context` locally and discard the
   explicit-empty-icon convention from the proposed implementation.
   Verification: the starting diff contains no stale reversal of prior merged
   work.

2. Change each application include of `components/button.html` to use `only` and
   verify that all values consumed by that button are passed explicitly.
   Verification: inspect every button include found under the service template
   roots; do not count examples inside `button.html` as callsites.

3. Keep `button.html` defaults for genuinely optional parameters, but do not
   claim that `default` filters isolate inherited context.
   Verification: component examples render text, icon-and-text, icon-only, link,
   and submit buttons correctly.

4. Replace the filesystem scanner with behavior tests. Cover an omitted icon and
   title under hostile parent context, an explicit icon-only button, the
   spot-create actions, and the nested delete modal.
   Verification: `cd services/surfhub && uv run pytest surf/tests/test_button_component.py`.

5. Run the aggregate check and inspect one representative accessible rendering.
   Verification: `make check`; spot-create actions retain their visible names and
   the delete modal renders only its intended trash icon.

6. Review only the updated `main...HEAD` diff, then update PR 35 after explicit
   approval to push.
   Verification: `git diff --check main...HEAD` and a pre-land review show only
   button isolation and its tests.

7. After explicit merge approval, merge PR 35 and verify remote `main` contains
   the reviewed result. Remove this completed plan and its index row as part of
   closeout; do not start PR 36 before this checkpoint.
   Verification: GitHub reports PR 35 merged and the new `main` tip contains its
   merge.

## Risks And Open Questions

- `only` intentionally removes ambient context. A missed explicit argument can
  change one button, so all callsites must be rendered or inspected before
  landing.
- This is a markup and accessibility correction, not a layout change. Broad
  cross-browser testing is unnecessary unless the representative render exposes
  a visual difference.

## Completion Criteria

- [ ] Every real shared-button include has an explicit context boundary.
- [ ] Parent `icon` and `title` variables cannot alter text-only buttons.
- [ ] Intentional icon-only and delete buttons preserve accessible names.
- [ ] No template-source scanner or new component abstraction is introduced.
- [ ] Focused tests and `make check` pass.
- [ ] PR 35 is merged and the PR 36 execution baseline includes it.
- [ ] No product specification or architecture update is needed because behavior
  remains within the existing UI contract.
