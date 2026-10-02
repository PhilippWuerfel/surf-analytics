# HTMX 1.9.12 to 2.0.11

**Date:** 2026-10-02
**Status:** Proposed — implementation requires owner approval.

## Outcome

The Django UI uses a locally vendored, checksum-verified HTMX 2.0.11 instead of
1.9.12. Existing HTMX interactions, Django CSRF protection, and Alpine behavior
continue to work. This document plans the change; it does not authorize or
perform the upgrade.

## Context

The [web architecture decision](../decisions/web-architecture.md) retains HTMX
1.9.12 until a separate CSRF/event integration migration is undertaken. The
current version is pinned by
[`fetch-vendor-js.sh`](../../services/surfhub/scripts/fetch-vendor-js.sh) and
[`vendor.sha256`](../../services/surfhub/scripts/vendor.sha256). The browser
loads the downloaded asset from `theme/static_src/vendor/htmx/` via
[`base.html`](../../services/surfhub/templates/base.html); no `django-htmx`
Python package is involved.

The target is **2.0.11**, not HTMX 4.x (which is a separate major migration).
The [official 1.x to 2.x guide](https://htmx.org/migration-guide-htmx-1/)
says most apps need little or no code change, but documents changed defaults
and removed legacy features. Repository search found no `hx-on`, `hx-sse`,
`hx-ws`, `hx-ext`, or `hx-delete` usage in first-party templates/JS. Treat this
as a scoped finding to recheck at implementation time, not a guarantee of
browser compatibility.

## Scope

- Upgrade only the vendored HTMX browser asset to 2.0.11 and its checksum.
- Verify existing GET/POST interactions, partial rendering, CSRF protection,
  and Alpine initialization; change integration code only where tests show a
  regression.
- Add focused regression coverage where practical, and update the current
  architecture decision once the upgrade is accepted and verified.

## Non-Goals

- HTMX 4.x, `django-htmx`, a new frontend framework, or a new application API.
- Do not refactor Django views or template components, or update unrelated
  dependencies, unless required to fix a verified HTMX 2.0.11 regression.
- A deployment or production rollout as part of this plan.

## Work

1. **Confirm scope and baseline before editing.** Recheck HTMX release and
   [migration guide](https://htmx.org/migration-guide-htmx-1/), search templates
   and first-party JS for HTMX attributes, APIs, events, extensions, inherited
   attributes, and cross-origin requests. Confirm current behavior with the
   existing 1.9.12 asset; record any pre-existing failures so they are not
   mistaken for upgrade regressions. In particular check whether `hx-trigger`
   intersection scrolling and `htmx.ajax()` promises work in the current UI.
   Verification: `rg -n 'hx-|htmx[.:]' services/surfhub --glob '*.html' --glob '*.js' --glob '!*.min.js'`
   and a local browser baseline for the flows in step 4.

2. **Update the pinned vendor asset, not generated output by hand.** Change
   only the HTMX version URL/message in `services/surfhub/scripts/fetch-vendor-js.sh`;
   obtain and review the 2.0.11 `dist/htmx.min.js` from the pinned upstream
   version, update its SHA-256 entry in `services/surfhub/scripts/vendor.sha256`,
   and run the existing download/check process. Do not edit downloaded
   `theme/static_src/vendor/` or collected `static/` as source files. Keep
   Alpine, Leaflet, and Plotly pins untouched.
   Verification: `make vendor` checks **all** vendor hashes; `make assets`
   builds the frontend with the new pin. Check the browser serves 2.0.11.

3. **Check integration points and fix only proven incompatibilities.** In
   `services/surfhub/templates/base.html`, verify that `htmx:configRequest`
   still adds the cookie-derived `X-CSRFToken` header for same-origin HTMX
   requests. In `services/surfhub/surf/templates/surf/spot_detail.html`, verify
   that `htmx:afterSwap` exposes the expected target, forecast Alpine content
   initializes, and the three `htmx.ajax(...).then(...)` lazy loads set their
   `data-loaded` markers only after success. Check that the session-list view
   still receives `HX-Request` and returns rows rather than a full page. The
   official 2.x guide does **not** require renaming these two JavaScript event
   names; avoid a speculative rewrite. If a behavior differs, make the smallest
   localized fix and document the observed failure.
   Verification: inspect request headers and responses in browser network
   tools; compare behavior against step 1.

4. **Exercise the user-facing flows with real CSRF enforcement.** With a local
   authenticated account and representative spot/session/check data, check:
   spot detail's forecast day switch (including Alpine-powered visualization),
   Insights and Log tab lazy loads, favorite toggle, notes edit/save,
   preferences edit/save/cancel/suggest, session-list and spot-check partials,
   log pagination, and the shared infinite-scroll trigger. Confirm relevant
   GETs render once, swaps land in the right element, subsequent paging loads
   the right rows, and POSTs persist without a 403. For the favorite toggle,
   explicitly verify the CSRF header: unlike the forms, that button has no
   `{% csrf_token %}` field. Check keyboard interaction and visible errors on
   these same flows; do not redesign them.
   Verification: browser network/console inspection and comparison with the
   1.9.12 baseline. Do not use Django's default test CSRF bypass as evidence
   that a browser POST is protected.

5. **Add regression checks proportional to the findings.** Add or adjust
   focused Django tests for any changed server contract (notably `HX-Request`
   partial rendering) and, where practical, a CSRF-enforcing Django client
   test (`Client(enforce_csrf_checks=True)`) for the favorite POST with and
   without a token. Such server tests cannot prove that HTMX JavaScript sends
   the header or fires swap events: retain the browser checks in step 4, and
   add browser automation only if the existing project workflow supports it
   without a new dependency. If CSRF or event handling fails, reproduce it
   before changing code and retest after the fix.
   Verification: targeted pytest tests, then `make check`.

6. **Review the result and update durable guidance.** Confirm the final diff is
   limited to the vendor pin/hash, necessary integration fixes/tests, and
   documentation. Once the 2.0.11 behavior is verified and the owner approves
   the migration, replace the now-stale 1.9.12 retention consequence in
   `docs/decisions/web-architecture.md` with the accepted version choice and
   rationale. Check `docs/architecture.md` only if its system description
   changes. Follow the plan lifecycle in [plans README](README.md) when work
   completes; do not leave an active plan describing completed work.
   Verification: `make check`, `git diff --check`, reviewed browser results,
   and owner review before any commit, push, or deployment.

## Risks And Open Questions

- 2.x defaults differ for smooth scrolling, DELETE parameter placement, and
  cross-origin requests. No current first-party `hx-delete` or cross-origin HTMX
  request was found; if the baseline search reveals one, assess it before
  changing the pin. Verify actual scrolling behavior rather than changing
  defaults preemptively.
- Normal Django tests do not execute HTMX/Alpine; Django's default test client
  does not enforce CSRF unless explicitly configured. The testing settings
  disable the *secure-cookie flag*, not the CSRF middleware. Successful server
  tests alone are insufficient for this upgrade.
- HTTP error paths (for example invalid form, expired CSRF token, or failed lazy
  load) need observation in the browser. Define a fix only for a demonstrated
  regression; avoid unrelated error-handling redesign.
- The currently accepted decision explicitly retains 1.9.12. This proposed
  plan does not supersede it; get approval before implementing the new version
  and update the decision in the implementation change.

## Completion Criteria

- [ ] The approved vendor script pins 2.0.11 and its verified checksum; `make vendor` and `make assets` pass.
- [ ] Existing HTMX GET/POST, pagination, and Alpine flows pass browser checks against the baseline; CSRF is verified on the favorite POST.
- [ ] Focused regression tests and `make check` pass; any remaining gaps are recorded for owner review.
- [ ] The accepted web architecture decision reflects the verified version; the active-plan index and plan lifecycle are updated after completion.
