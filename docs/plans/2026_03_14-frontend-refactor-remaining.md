# Frontend Refactor — Status & Remaining Work

## Context

The frontend refactor was planned in 5 phases to establish a unified design foundation before building new features (recommendations, alerts, trip planner). Significant progress has been made. This plan assesses what's done, what's obsolete, and what remains to "finish" the refactor.

## Phase Status

### Phase 1: Design Tokens + Components — COMPLETE

All items shipped:
- Design tokens in `styles.css` via Tailwind v4 `@theme` (primary, danger, success, accent, text hierarchy, weather colors)
- `@tailwindcss/forms` plugin active, inline `<style>` blocks eliminated
- `button.html` component: 5 variants, 2 sizes, 8 icons, 20+ templates adopted
- `badge.html` component: 6 variants, 2 sizes, icon support
- No raw color classes (`bg-blue-600`) remain in templates

**Nothing to do.**

### Phase 2: Action Bar + Navigation — COMPLETE

Done:
- Back links use button component consistently (ghost + arrow-left)
- Heroicons used consistently across all templates
- Delete confirmation modals exist on all detail pages
- Delete trigger buttons migrated to button component with `alpine_click` param
- Modal cancel buttons migrated to button component with `variant="secondary"`

Obsolete/dropped:
- `action_bar.html` component — unnecessary abstraction
- Breadcrumbs — back buttons provide sufficient navigation

### Phase 3: Forecast Rework — COMPLETE

All major items shipped (and exceeded original plan):
- HTMX day pagination (today pre-rendered, future days lazy-loaded)
- Daylight-aware time slider with sunrise/sunset zones
- Polar compass with swell/wind direction arrows, collision-detected labels
- Best range wedges on compass (swell blue, wind teal) from user preferences
- Tide curve as smooth Bezier in time slider + high/low extremes
- Synced sparkline rows (swell height, period, wind speed, gust, directions)
- Interactive pointer drag across time slider + sparklines
- Chart colors from centralized `chart-colors.js` tokens (weather + rating)

**Nothing to do.**

### Phase 4: Session Pages — PARTIALLY DONE

Done:
- Session list HTMX pagination (20/page, infinite scroll)
- Spot check list pagination (20/page on session list, 5/page on log tab)
- Scrollable containers with vh-based max-heights

| Item | Recommendation |
|------|----------------|
| Session detail layout redesign | **Defer** — functional, not blocking |
| Star rating picker | **Defer** — select dropdowns work fine |
| Visual wave size selector | **Defer** |
| Rating indicator in list rows | **Defer** |

### Phase 5: HTMX + Architecture — COMPLETE

Done:
- Services layer exists (`services.py` with chart data, preference derivation)
- Views reasonably thin
- Forecast day lazy-loading via HTMX
- Favorites/notes/preferences use HTMX partials
- Spot list filtering works (Alpine.js client-side)
- Spot detail tabs: lazy-load Insights + Log via HTMX endpoints
- Session/check list: HTMX infinite scroll pagination with `intersect root:#id`
- HX-Request detection in views for partial responses
- Spot list: scrollable container (client-side filtering scales fine)

**Nothing to do.**

---

## Remaining Work

### ~~0. Screenshot baseline~~ — DONE
Captured via playwright-cli.

### ~~1. Spot detail tab lazy-loading~~ — DONE
Insights and Log tabs lazy-loaded via HTMX (`/spots/<id>/tab/insights/`, `/spots/<id>/tab/log/`). Alpine.js `data-loaded` guard prevents re-fetching. CDN scripts always in `<head>` (browser-cached).

### ~~2. Session list pagination~~ — DONE
Infinite scroll with `hx-trigger="intersect root:#session-rows"`. 20/page for session list, 5/page for log tab. Spot checks also paginated (20/page on session list, 5/page on log tab). Scrollable containers with vh-based max-heights.

### ~~3. Button cleanup~~ — DONE
6 raw buttons migrated to button component. New `alpine_click` parameter added to `button.html` for Alpine.js `@click` handlers.

### ~~4. Alert component~~ — DONE
`components/alert.html` with 4 variants (info, warning, success, danger). Migrated alerts in session_create, session_edit, weather_timeline, base.html flash messages.

---

## Deliberately Skipped

- Session detail hero/layout redesign — functional, not blocking
- Star rating picker / wave size visual selector — defer to session UX focus
- Action bar component — over-abstraction
- Breadcrumbs — unnecessary for this app's depth
- Spot list server-side filtering — client-side scales fine
- Full view restructuring — already adequate
- API layer — not needed until mobile app

## Decisions

- **Spot detail tabs**: Loading spinner while fetching Insights/Log partials
- **Session list pagination**: 20 per page, filters preserved via URL query params
- **Scope**: All 4 items + screenshot baseline

## Verification

After each change:
- `uv run ruff format . && uv run ruff check .` from `services/surfhub/`
- `pytest .` from `services/surfhub/`
- playwright-cli screenshots of affected pages, compare before/after
