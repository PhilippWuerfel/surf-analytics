# ADR 012: Navigation restructure to Home/Spots/Map/Plan

[Decision index](README.md)

**Date**: 2026-03-04
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: 4-item nav: Home / Spots / Map / Plan. Desktop uses inline pill tabs at sm: breakpoint (640px+). Mobile uses fixed bottom tab bar with a 5th Account item (dropdown with Log, Settings, Logout).

**History**: Originally Home/Spots/Log/Plan. Later, Map was promoted from an in-page toggle on the spots page to a first-class nav item, replacing Log. Log moved to Account dropdown (mobile) and remains accessible via `/sessions/`.

**Rationale**: Map deserves top-level access — it's a primary browsing mode, not a sub-view of spots. Separating list and map into distinct nav items removes the need for an in-page toggle and simplifies each page.

**Alternatives considered**:
- Hamburger menu on mobile: Tested first, but hides navigation behind a tap. Bottom tab bar keeps all items visible.
- md: breakpoint (768px) for desktop nav: Broke at 150% browser zoom. sm: (640px) is more resilient.
- Keep List/Map toggle on spots page: Replaced by promoting Map to nav — simpler, more discoverable.
- "Logbook" vs "Log": "Log" is shorter; now lives in Account dropdown rather than main nav.
