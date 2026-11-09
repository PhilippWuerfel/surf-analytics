# Basecoat and Django Cotton Integration

**Date:** 2026-10-03
**Status:** Active — implementation and bounded shared cleanup are complete through packages 3–6; the combined fast suite, lint/format and CSS build pass. Packages 1 and 2 were independently reviewed. Dedicated final browser interaction acceptance remains pending by owner approval; no merge or deployment is authorized.

## Goal

Use Basecoat and Django Cotton for standard UI components across the application,
following the [web architecture decision](../decisions/web-architecture.md).
Preserve existing UX first: content, compact layouts, navigation placement and
interactions. Collect UX redesign proposals separately for owner approval;
do not mix them into the component conversion.

## Implemented

- Django Cotton 2.7.2 and Basecoat 1.0.2 remain locked in the existing toolchain.
  Shared components live in `templates/cotton/ui/` and use `c-ui.*` with `only`
  isolation and explicit inputs, including CSRF tokens. See the durable
  [shared API](../architecture.md#shared-component-contract).
- Spot list, detail header/actions/tab and forecast-day controls, edit form and
  deletion dialog use the shared namespace and extend `templates/base.html`.
  The single `src/styles.css` entry imports `src/components.css` and the separate
  composition sources `src/spots.css`, `src/logs.css`, `src/home-map-plan.css` and
  `src/shell-accounts.css`; development and production use the same entry.
  Basecoat styling opts in at `.ui` components and excludes visualization
  interiors; no Basecoat reset or separate stylesheet/base-template pipeline remains.
- Deletion dialogs accept caller-owned IDs, title/text, labels and POST target;
  native modal behavior, Cancel autofocus, explicit CSRF and compact triggers
  remain. Bound-field rendering now also covers checkbox-first layout and
  ordinary number/date-time/select/file widgets, help and errors; widgets remain
  authoritative and searchable country behavior is retained.
- Field-error handling, accessible labels/focus, favorite synchronization and
  permission-correct controls are implemented. Existing toolbar add/reset
  positions, inline detail actions, compact management icons, list max-heights
  and yellow/gray filled/outline favorite stars are retained.

- Package 2 converts the remaining spot forms and Insights/Log standard controls,
  including nested notes/preferences HTMX flows. Shared `control`, `alert`, `hint`
  and `spinner` components serve concrete callers; existing field/button/link/card
  components are reused. The redundant outer notes swap ID is removed. Map
  containers nested in cards explicitly mark their visualization boundary.

- Package 3 converts session list/create/edit/detail, check create/edit/detail,
  the session form reused by check conversion, and the four list/log row partials.
  Filters, selection/bulk-delete confirmation, scroll limits, pagination and lazy
  check loading retain their existing behavior. Detail deletion uses the shared
  native dialog with explicit CSRF. Bound values, field/non-field errors and
  imported tracking details remain. Log layout lives in `src/logs.css`, imported
  by the existing shared entry; blue wave-size and amber check badges remain.
  `alert` now accepts the concrete session-entry `success` variant.
- Home/Map/Plan standard cards, quick-check links, badges and map-filter controls
  now use shared components. Existing placeholder content, map JavaScript and
  favorite/visibility behavior remain; the map boundary is explicitly isolated.
- Shared shell navigation/messages, settings and browser account controls now
  use the shared namespace. Desktop/mobile placement, Alpine menus, logout POST,
  CSRF, bound errors and authentication/confirmation flows remain. Email templates
  and admin are unchanged. Informational pages are prose-only and deliberately
  retain their existing markup/copy; six HTTP regressions protect both languages,
  headings/lists and external-link attributes.
- The legacy badge/delete-modal/spinner includes were removed in package 3.
  Button/form-field/alert/hint includes reached their last callers in packages
  4–5 and are now removed. Pagination and spot-info domain includes remain.

Map/chart interiors remain specialized by design. Template paths below are under
`services/surfhub/surf/templates/surf/` unless prefixed with `templates/`, which
refers to `services/surfhub/templates/`.

## Cleanup Checkpoint

The owner approved this bounded package after checkpoint `ac23183`: return deliberate 404s for denied inline preference partial/save requests, correct the overlapping check-conversion redirect, and remove only audit-confirmed A1–A5 dead code. The full check passes: **618 passed, 2 deselected**. The checkpoint had 627 passing plus four failing tests; this package fixes those four, removes 14 tests exclusive to retired helpers, and adds one overlap regression (13 fewer test cases net). Score-breakdown capability and registered Celery tasks remain. Audit evidence is retained locally in `.playwright-cli/unused-ui-audit.md`.

The standalone preferences URL returns 404 in the actual app. Inline edit, save and cancel remain functional for the designated disposable spot at 1440×900 and 390×844; no horizontal overflow or browser console errors/warnings were observed. Detailed local evidence is under `.playwright-cli/ui-cleanup-*`. This closes the approved cleanup/removal acceptance only; the larger integrated spot-surface and remaining page acceptance stays pending.

## Package Status And Final Acceptance

The implementation packages below are technically complete. The remaining gate
is dedicated actual-app desktop/mobile acceptance across the combined surfaces.
Superseded shared primitives were removed after their final callers migrated;
legitimate page-specific HTMX partials and specialized visualization code remain,
without a compatibility wrapper or parallel design system.

1. **Shared primitives and assets — independently accepted.** Application-wide namespace,
   shared asset entry/tokens, generic delete dialog and bound-widget field
   foundation are in place. Superseded namespace, stylesheet/build entry,
   intermediate base template and obsolete test naming are removed. Existing
   generic includes have now reached their final callers and are removed.
2. **Remaining spot surfaces — independently reviewed before standalone-page removal.** Converted `spot_create.html`,
   `spot_csv_upload.html` and the standard controls
   in `includes/insights_tab_partial.html`, `includes/log_tab_partial.html`,
   `includes/spot_notes_partial.html` and `includes/spot_preferences_partial.html`.
   Preserve country search, coordinate selection/read-only edit coordinates,
   file upload feedback, per-user preferences, lazy tab loading and HTMX
   edit/save/cancel behavior.
3. **Sessions and spot checks — automated verification complete; browser acceptance deferred.** Converted session list/create/edit/detail and
   spot-check create/edit/detail templates, their list/log row partials and
   destructive controls. Verify filters, selection/bulk deletion, infinite
   scroll, check-to-session conversion, imported tracking data and existing
   condition visualizations.
4. **Home, Map and Plan — implemented and coordinator-verified; browser acceptance pending.** Converted standard controls/cards in `home.html`,
   `spot_map.html`, `plan.html` and the map's `includes/spot_filter_toolbar.html`.
   Preserve current content, search/filter/favorite behavior, map markers/popups
   and recommendation/planner behavior; do not fill in unfinished features.
5. **Shared shell and accounts — implemented and coordinator-verified; browser acceptance pending.** Converted controls and messages in
   `templates/base.html`, `templates/user_settings.html` and the browser pages under
   `templates/registration/`: login/signup, resend verification, password
   change/reset and their confirmation states. Preserve desktop navigation,
   mobile bottom tabs, account menus, footer and application-managed email
   authentication. Email templates and Django admin are not browser-component
   conversion targets.
6. **Informational pages and cleanup — inspected and coordinator-verified.**
   `templates/about.html`, `templates/imprint.html` and `templates/privacy.html`
   need no standard-control conversion; preserve their prose markup/copy rather
   than adding unnecessary wrappers. Six HTTP regressions protect that decision.
   Final source-reference checks found no callers of retired generic includes;
   shared primitives and domain styles retain consumers. Architecture and build
   instructions describe the resulting single-entry structure.

## Handoff Notes For Page Packages

- Reuse the [shared API](../architecture.md#shared-component-contract); do not
  add another asset entry, page-wide Basecoat scope or duplicate design tokens.
  Use `ui-icon-button` for existing compact actions. Domain layout selectors for
  the converted spot pages use `spot-page-*` in `src/spots.css`.
- Shared Cotton `alert`, `hint` and `spinner` serve converted callers. All retired
  generic includes are removed; no new caller should use the old namespace.
- `spot_info_box.html` is spot-domain presentation, not a generic card API.
  `infinite_scroll_trigger.html` may remain a plain HTMX partial: preserve query
  parameters, `intersect root:#<container>` and `outerHTML` replacement. Its
  spinner has migrated with the spot full-page and pagination partial callers.
- Remaining forms have radio groups (CSV type/spot visibility), upload feedback,
  preference angle controls and page-specific error summaries. Keep these
  specialized structures unless the consuming package needs a small shared-field
  extension. Do not discard existing widget attributes/classes.
- Apart from the owner-approved standalone-page removal below, packages 1–2
  change templates and CSS (plus tests/docs/build wiring), not chart JavaScript,
  providers, permissions or schema. The existing coordinator-owned
  preview now autoreloads Django source; workers do not control its process.

## Resolved Foundation Live-Browser Regression

The first live review found unstyled component roots: `section.ui.card` had
`display: block`, transparent background and zero radius; native selects were
square/clipped and mobile search overlapped a filter. At 07:12 UTC the browser,
local HTTP and generated stylesheet had identical bytes (SHA-256
`65fa0a34519c8d3841ba9125a814b961ca8ffa0d1372cd5cd8dec5b0a27cca0b`). Django static
discovery selected the expected file. This was not a stale-asset diagnosis.

The original `@scope (.ui)` placed component elements at the scope root, while
Basecoat's bare selectors matched descendants; CDP showed none of the scoped
card rules matched. The CSS-only correction starts scopes at `:has(> .ui)` and
excludes `:scope > :not(.ui)` siblings while preserving all visualization
exclusions. No page/interaction redesign or additional markup is involved.

The independent actual-app Playwright recheck at 1440×900 and 390×844 verified
matched Basecoat rules, computed card/select/button styles, compact layouts and
visualization isolation. The coordinator accepted that foundation report before
package 2 began. Reviewed CSS SHA-256 was
`830ca0bf7de14c38982870a23e933a7895a4d86da3ec4b6a33b0f4ffa872ba82`; later package
builds necessarily change it. Evidence/limits are in ignored
`.playwright-cli/ui-review-final-report.md`. This clears package 1 only; each
new composition still requires actual-app browser verification.

## Owner-Approved Standalone Preferences Removal

The owner approved removing the unlinked standalone editor instead of fixing
its inherited save defect. Its route, view, ModelForm, page and exclusively used
angle-picker template wrapper are removed, with no compatibility route or
redirect. Standalone-only tests and the now-unused compact-help field option
are removed; shared field validation and inline ownership/CSRF coverage remain.

Preferences continue through **Insights → My Optimal Conditions → Edit**, using
the existing HTMX partial/save endpoints. Shared angle-picker JavaScript, maps,
models, preference data and automatic derivation behavior remain unchanged.
There is no pending standalone-form repair or auto-derivation redesign.

## Deferred Observations — Not Implementation

- The create-map placeholder text remains in its initialized Leaflet container,
  and the CSV drop-zone's decorative “Click to upload” text is not itself a file
  chooser trigger. The existing native file button and CSV drag/drop work.
  These pre-existing behaviors are not broadened into this conversion.
- `spot_preferences_suggest` still renders the partial with an empty context for
  denied visibility, unlike the partial/save endpoints fixed in this package.
  It was outside the authorized fix; handle as a separate permission-response
  follow-up rather than broadening this cleanup.

No new redesign is proposed or implemented in packages 1–2. Previously recorded
country-create feedback, mobile account/password layout and chart-resize
observations remain owned by the known-issues plan below. Component conversion
is not approval to redesign those flows.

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
- The approved standalone-removal/inline-preferences slice was verified on the
  local app at `http://127.0.0.1:8031`, using the designated disposable spot
  (146): retired `/spots/146/preferences/` returned 404; inline edit/save/cancel
  worked at desktop 1440×900 and mobile 390×844. Browser console was clean and
  measured document width matched each viewport. No original records/accounts
  were modified. Broader integrated spot-page acceptance remains pending; do not
  treat this narrow cleanup verification as completion of all converted pages.
- Review documentation, local links and `git diff --check` before completion.

## Evidence So Far

- Package 1: `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1
  uv run pytest surf/tests/test_ui_components.py -q` passed with 60 focused tests
  (run from `services/surfhub`). `DJANGO_SETTINGS_MODULE=surfhub.settings.testing
  UV_LOCKED=1 make check` passed with 607 passed and 2 deselected, plus lint and
  format checks. Production CSS compilation passed with `npm run build` from
  `services/surfhub/theme/static_src`, using the single shared entry. A local
  PostCSS inspection also verified development import/watch dependencies, emitted
  semantic tokens, scoped Basecoat selectors, visualization exclusions and a
  single production CSS output. These are source/build checks, not browser tests.
- Pre-foundation Chromium layout checks used isolated Django test-rendered HTML, not
  new records in the restored database. List/detail/edit at both widths had no
  horizontal overflow or console errors/warnings; filter/reset and dialog
  Escape/focus checks passed. Screenshots are ignored under
  `.playwright-cli/compact-{list,detail,edit}-{desktop,mobile}.png`.
- The independent foundation recheck subsequently passed on the actual backup
  app: list filters/favorites, edit validation/save, lazy tabs, native dialog
  Cancel/Escape/focus, computed component styling and map/chart isolation. It
  independently reran 607 fast tests and lint/format checks. Foundation acceptance
  does not establish acceptance of package 2 or later converted page groups.
- Package 2: the focused component/spot suite passed **84 tests**; final
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 UV_NO_SYNC=1
  make check` passed **631 tests, 2 deselected**, lint and format checks. Existing
  `npm run build` passed. Compiled, HTTP-served and browser-fetched CSS SHA-256
  agree: `161edd9ef648dd9365a6b4d81f745402dfeecbfe487d2dde9272c0828fc51ec0`.
  Documentation links and `git diff --check` passed.
- Cleanup checkpoint: `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 UV_NO_SYNC=1 make check` passed lint, format and **618 tests, 2 deselected**. Four visibility regressions now require HTTP 404 for denied inline preference partial/save GET/POST requests; no state mutation/leak assertions remain. A conversion-overlap regression confirms redirect to the valid conversion URL and byte-for-byte unchanged existing session/check fields. The 14 removed direct tests covered only the retired hourly-weather adapter and superseded `_mean_angle`/`_bin_linear` implementations; all useful session/check detail-context and rendering tests remain. Source-reference checks found no remaining A1–A5 helper/schema names; Django resolves `base.html` to the retained project template. No asset source changed, so no rebuild was needed.
- Actual-app browser verification used the existing `p2-final` session and designated disposable spot 146: the removed `/spots/146/preferences/` returned 404; Insights inline preferences edit, save (unchanged values), and cancel returned to display state at 1440×900 and 390×844. Document width matched viewport width and console reported zero errors/warnings after the interactions. Artifacts: `.playwright-cli/ui-cleanup-old-url-desktop.png`, `.playwright-cli/ui-cleanup-inline-{detail,edit}-desktop.png`, `.playwright-cli/ui-cleanup-inline-{edit,saved}-mobile.png`, plus snapshots/logs with the `ui-cleanup-` prefix. The retired URL's expected 404 response was observed.
- Package 2 worker verification uses the actual app with dedicated disposable
  records at both required sizes, not substituted HTML. It covers create country
  search/map click/marker drag/manual coordinates and validation/save; CSV native
  chooser/drop/empty-file error/import/duplicate feedback; notes save/cancel;
  inline ranges/weights/save/cancel/angle drag; lazy Insights/Log loads; and real
  forecast/condition/tracking charts plus metric changes. New nested-card map
  boundaries have zero scoped Basecoat matches in the sampled live nodes.
  The subsequently approved standalone-page removal is verified separately.
  No live pagination exhaustion or
  auto-suggest threshold setup is claimed. Independent package 2 review is
  recorded in `.playwright-cli/spots-package2-review.md`; detailed worker evidence
  is retained in ignored `.playwright-cli/spots-package2-report.md`. Final desktop/mobile full-page checks
  also rechecked Home/Map: no overflow or browser console/page errors. OSM tile
  aborts during map initialization/navigation were observed; final tiles loaded.
- An earlier npm audit flagged existing `brace-expansion` 5.0.9 through the
  development build-tool chain. Basecoat adds no transitive dependencies; no
  unrelated dependency update or risk acceptance is part of this integration.

## Package 3 Verification Checkpoint

- Ten additional HTTP/render regressions cover the five create/edit/conversion
  form paths, invalid bound values and accessible errors, explicit dialog CSRF
  and deletion targets, other-user denial, filters, selection and lazy check
  loading. The existing conversion-overlap and tracking suites remain.
- `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 UV_NO_SYNC=1
  make check`: **628 passed, 2 deselected**, Ruff lint and format passed.
- Existing `npm run build` passed using the shared entry. No dependency or vendor
  source changed; no install/provider request was needed.
- Actual-app acceptance at 1440×900 and 390×844 is **pending**. The previous
  browser worker reported connection refusal and verified no package-3 flows;
  its interrupted attempt is not acceptance evidence. The coordinator restarted
  the local preview in a visible process pane on port 8031 and verified login
  HTTP 200, without migrations or seeding.
- The owner approved technical closeout/publication of package 3 and continued
  conversion of packages 4–6, while deferring dedicated browser interaction
  acceptance until the combined final review. Owner rough browser tests may run
  meanwhile but are not yet recorded as passing evidence. The coordinator reran
  the full fast check: **628 passed, 2 deselected**, lint and format passed.
  Automated rendering is not browser acceptance; the overall plan stays active.

## Packages 4–6 Verification Checkpoint

- Coordinator reviewed the worker changes and independently reran
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 UV_NO_SYNC=1
  make check`: **681 passed, 2 deselected**, Ruff lint and format passed.
  Added suites contain 28 Home/Map/Plan, 19 shell/account and six informational
  HTTP/render tests. Login/logout CSRF, activation, password change/reset,
  user-scoped activity, map filtering and hostile parent context are covered.
- Existing `npm run build` passed after both composition sources were imported
  into `src/styles.css`. No dependencies/vendor sources changed; no install or
  live-provider request was required. Local and HTTP-served CSS bytes agree
  (SHA-256 `705e7af01dbdd313feb303710446c19a43020c5bd51c4cf9779e018faa31805b`).
  Login, password-reset and the three informational pages returned HTTP 200;
  these are availability checks, not browser acceptance.
- Final source checks found no HTML/Python/first-party JavaScript references to
  the seven retired generic includes. The two retained domain/HTMX includes and
  the searchable country widget keep real consumers. Cotton primitives and domain
  class names retain source consumers; this is not computed-style evidence.
- Next: perform actual-app acceptance at 1440×900 and 390×844 across spot,
  session/check, Home/Map/Plan, shell/accounts and informational pages. Exercise
  filters/favorites, HTMX/lazy pagination, form validation/save, conversion,
  destructive-dialog Cancel/Escape/focus, menus/auth/password and visualization
  isolation. Record any unavailable scenarios explicitly. Preserve original
  records; use only designated disposable records for mutating tests.

## Completion

- [x] Remaining standard UI surfaces use shared Basecoat/Cotton components.
- [ ] Existing content, layout, auth/domain behavior and visualizations are retained.
- [ ] Regression, asset and desktop/mobile interaction checks pass for all converted surfaces.
- [ ] Live-app spot acceptance is complete, with evidence limits recorded accurately.
- [x] Each completed package removes superseded primitives/styles when their last
      callers are converted, without compatibility wrappers or a parallel design system.
- [x] Final source-reference checks pass; durable docs describe the resulting implementation.
