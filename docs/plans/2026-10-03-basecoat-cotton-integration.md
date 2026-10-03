# Basecoat and Django Cotton Integration

**Date:** 2026-10-03
**Status:** Active — spot components integrated; full application-wide conversion approved, remaining work packages to schedule.

## Goal

Use Basecoat and Django Cotton for standard UI components across the application,
following the [web architecture decision](../decisions/web-architecture.md).
Preserve existing UX first: content, compact layouts, navigation placement and
interactions. Collect UX redesign proposals separately for owner approval;
do not mix them into the component conversion.

## Implemented

- Django Cotton 2.7.2 and Basecoat 1.0.2 are locked and included in the existing
  Django/Tailwind build. Cotton components live in `templates/cotton/spot_ui/`;
  callers use `only` isolation and explicit inputs, including CSRF tokens.
- Spot list, detail header/actions/tab and forecast-day controls, edit form and
  deletion dialog use Cotton/Basecoat. `spot-ui.css` is scoped to `.spot-ui` and
  loaded on list/detail/edit through `templates/spot_ui/base.html`.
- Field-error handling, accessible labels/focus, favorite synchronization and
  permission-correct controls are implemented. Existing toolbar add/reset
  positions, inline detail actions, compact management icons, list max-heights
  and yellow/gray filled/outline favorite stars are retained.

Shared navigation, other pages, detail-tab contents, maps and chart interiors
have not been converted. Template paths below are under
`services/surfhub/surf/templates/surf/` unless prefixed with `templates/`, which
refers to `services/surfhub/templates/`.

## Remaining Work

Each package deletes superseded shared primitives and styles when their last
callers are converted, rather than deferring cleanup to the end. Keep legitimate
page-specific HTMX partials and specialized visualization code; add no wrapper
compatibility layer or parallel design system.

1. **Shared primitives and assets.** Reuse the existing Cotton button/link, badge,
   card, field, icon and empty-state components across pages. Generalize the
   spot-specific deletion dialog for session/check callers. Convert shared
   alerts, hints, spinners and spot-info presentation from `templates/components/`;
   retain infinite-scroll request/target behavior. Extend field presentation for
   the existing checkbox, select, date/time, number and file widgets. Consolidate
   common styling and asset loading as callers convert, preserving semantic
   colors and keeping standard styles out of Leaflet and chart interiors.
2. **Remaining spot surfaces.** Convert `spot_create.html`,
   `spot_preferences_edit.html`, `spot_csv_upload.html` and the standard controls
   in `includes/insights_tab_partial.html`, `includes/log_tab_partial.html`,
   `includes/spot_notes_partial.html` and `includes/spot_preferences_partial.html`.
   Preserve country search, coordinate selection/read-only edit coordinates,
   file upload feedback, per-user preferences, lazy tab loading and HTMX
   edit/save/cancel behavior.
3. **Sessions and spot checks.** Convert session list/create/edit/detail and
   spot-check create/edit/detail templates, their list/log row partials and
   destructive controls. Preserve filters, selection/bulk deletion, infinite
   scroll, check-to-session conversion, imported tracking data and existing
   condition visualizations.
4. **Home, Map and Plan.** Convert standard controls/cards in `home.html`,
   `spot_map.html`, `plan.html` and the map's `includes/spot_filter_toolbar.html`.
   Preserve current content, search/filter/favorite behavior, map markers/popups
   and recommendation/planner behavior; do not fill in unfinished features.
5. **Shared shell and accounts.** Convert controls and messages in
   `templates/base.html`, `templates/user_settings.html` and the browser pages under
   `templates/registration/`: login/signup, resend verification, password
   change/reset and their confirmation states. Preserve desktop navigation,
   mobile bottom tabs, account menus, footer and application-managed email
   authentication. Email templates and Django admin are not browser-component
   conversion targets.
6. **Informational pages and cleanup.** Apply shared components where needed in
   `templates/about.html`, `templates/imprint.html` and `templates/privacy.html`,
   without changing copy. Run a final dead-code/reference check across full-page
   and HTMX callers, shared primitives and styles. Update architecture and build
   instructions to match the final shared component/asset structure.

## Boundaries

- Preserve [spot visibility/ownership](../specs/spots.md),
  [surf-log behavior](../specs/surf-logs.md) and
  [account flows](../specs/accounts.md). Forms, permissions, validation and CSRF
  remain server-enforced; no allauth, React, API or HTMX upgrade is included.
- Keep chart geometry, unit/timezone conversion, providers, scoring, scheduling
  and database schema unchanged. Map/chart controls can use shared primitives;
  their rendering and interaction implementations remain specialized.
- The [known-issues plan](2026-10-02-known-issues-follow-up.md) owns existing
  country-create feedback, mobile account/password layout and chart-resize
  observations. Coordinate overlap rather than claiming those issues fixed by
  this conversion. [PR35](2026-09-05-pr35-button-context-closeout.md),
  [PR36](2026-09-05-pr36-chart-midnight-closeout.md) and the
  [HTMX upgrade](2026-10-02-htmx-2-upgrade.md) remain separate work.

## Checks For Remaining Implementation

- Render component tests with hostile parent context; check explicit attributes,
  bound values, field/non-field errors and CSRF tokens. Exercise authenticated,
  unauthenticated, owner/non-owner and staff paths at the affected endpoints.
- Run focused regressions, `make assets` and
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 make check`.
  Live-provider requests are unnecessary for this presentation work.
- Use the [browser workflow](../../.agents/skills/playwright-cli/SKILL.md) at
  1440×900 and 390×844. Compare existing content/layout, keyboard focus, error
  feedback, fixed-nav clearance, horizontal overflow and console/network errors.
  Check HTMX swaps and Alpine state after filters, favorites, pagination and form
  submissions; dialogs need Cancel, Escape and focus restoration checks.
- Check forecast-day changes, Insights/Log loads and map/chart rendering after
  shared CSS changes. Verify each remaining page group's flows above, including
  authentication and validation failures, not only its initial screenshot.
- Final live-app acceptance of the integrated spot pages is still pending on the
  local app at `http://127.0.0.1:8031`, using the owner's 2026-10-03 PostgreSQL 18
  backup. Local data is disposable and can be restored. Preserve original
  accounts and passwords; UI testing may create clearly designated disposable
  records in this database for save/delete checks. No extra isolated preview
  setup is required. Automated tests retain deterministic fixtures.
- Review documentation, local links and `git diff --check` before completion.

## Evidence So Far

- Latest implementation checks: 46 focused tests; `make check` passed with
  593 passed and 2 deselected; `npm run build` passed for both CSS entries.
  `make assets` also passed before the final compact-layout corrections.
- Latest Chromium layout checks used isolated Django test-rendered HTML, not
  new records in the restored database. List/detail/edit at both widths had no
  horizontal overflow or console errors/warnings; filter/reset and dialog
  Escape/focus checks passed. Screenshots are ignored under
  `.playwright-cli/compact-{list,detail,edit}-{desktop,mobile}.png`.
- Those checks do not establish full end-to-end acceptance against the backup.
  Shared navigation, map and chart interiors remain unchanged.
- An earlier npm audit flagged existing `brace-expansion` 5.0.9 through the
  development build-tool chain. Basecoat adds no transitive dependencies; no
  unrelated dependency update or risk acceptance is part of this integration.

## Completion

- [ ] Remaining standard UI surfaces use shared Basecoat/Cotton components.
- [ ] Existing content, layout, auth/domain behavior and visualizations are retained.
- [ ] Regression, asset and desktop/mobile interaction checks pass for all converted surfaces.
- [ ] Live-app spot acceptance is complete, with evidence limits recorded accurately.
- [ ] Each completed package removes superseded primitives/styles when their last
      callers are converted, without compatibility wrappers or a parallel design system.
- [ ] Final dead-code/reference checks pass; durable docs describe the resulting implementation.
