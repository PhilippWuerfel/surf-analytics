# ADR 020: Centralized chart color tokens

[Decision index](README.md)

**Date**: 2026-03-13 (updated 2026-03-16)
**Status**: Archived; current rules are documented in `docs/agent-rules/frontend.md`

**Decision**: Define chart colors (weather + rating) in two parallel sources: CSS custom properties in `styles.css` @theme for template classes, and `chart-colors.js` (WC global, renamed from `weather-colors.js`) with hardcoded hex values for JS visualizations. Weather best-range colors are variable-specific (blue tint for swell, teal tint for wind). Rating bucket colors use a color-blind friendly purple-grey-green palette.

**Rationale**: Colors were scattered across 3 JS files and templates with two conflicting schemes. CSS tokens serve templates, JS helper serves visualizations. Hex values hardcoded in JS because Tailwind v4 compiles to oklch format which requires complex parsing. Rating colors were added to the same system when Insights charts were redesigned (ADR-025) — same dual-source pattern avoids a third color definition location.

**Alternatives considered**:
- JS-only module: Templates can't import it, creates two sources of truth
- Keep red for swell: Goes against surf/meteo industry convention (blue = water/ocean)
- Single red for all best ranges: Ambiguous in mixed plots (which range is swell vs wind?)
- Separate `rating-colors.js`: Unnecessary fragmentation when `WC` already serves as the global color namespace

