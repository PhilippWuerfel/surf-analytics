# ADR 013: Spot list/map toolbar with auto-submit filters

[Decision index](README.md)

**Date**: 2026-03-05
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Single compact toolbar card on both spot list and map pages. Filters auto-submit on change via Alpine.js client-side filtering. "+ Add Spot" pill button embedded in the toolbar. Conditional clear link shown only when filters are active. Visibility dropdown includes Favorites filter.

**Rationale**: Reduces UI chrome. Client-side filtering via Alpine.js is instant (no server round-trip). Embedding add button in the toolbar eliminates redundant floating buttons. Same toolbar shared between list and map views via `spot_filter_toolbar.html` include.

**Alternatives considered**:
- Keep explicit Apply button: Required extra tap with no benefit since filters are simple selects.
- FAB (floating action button) for Add Spot: Discarded in favor of inline pill button to reduce visual noise.
- Server-side filtering: Replaced with Alpine.js client-side filtering for instant response.

