# ADR 023: Session list HTMX pagination

[Decision index](README.md)

**Date**: 2026-03-14
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Paginate all session and spot check lists with HTMX infinite scroll. Sentinel `<div>` with `hx-trigger="intersect root:#container-id"` auto-fetches next page when scrolled into view. Scroll containers use viewport-relative max-heights (`max-h-[50vh]`, `max-h-[30vh]`) so all page sections remain accessible. Four separate row partials (session list, check list, log sessions, log checks) — no shared template, since contexts differ significantly (checkboxes vs ratings, UTC vs local tz). Page sizes: 20 for session/check list pages, 5 for log tab.

**Rationale**: All 300+ sessions rendered at once, page grew infinitely. Fixed-height scroll containers with infinite scroll keep the page layout stable. `hx-trigger="intersect root:#id"` scopes IntersectionObserver to the scroll container (not viewport), preventing cascading fetches.

**Alternatives considered**:
- `hx-trigger="revealed"`: Uses viewport as IntersectionObserver root — fires immediately for elements inside overflow containers, causing infinite fetch cascades
- Traditional page navigation (prev/next links): Worse UX — user loses scroll position
- Shared row template with conditionals: Too many context differences between session list, log tab, and check list

