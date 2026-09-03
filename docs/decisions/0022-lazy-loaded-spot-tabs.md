# ADR 022: Spot detail HTMX lazy-loaded tabs

[Decision index](README.md)

**Date**: 2026-03-14
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Lazy-load Insights and Log tabs on spot detail page via HTMX. Only Forecast tab content loads on initial page load. Insights and Log tabs fetch their content from dedicated endpoints (`/spots/<id>/tab/insights/`, `/spots/<id>/tab/log/`) when first clicked. CDN scripts (Leaflet, Plotly) always load in `<head>` (browser-cached). Tab state managed by Alpine.js with `data-loaded` guard to prevent re-fetching.

**Rationale**: Spot detail loaded Plotly charts, Leaflet map, session stats, and session/check queries even when user only viewed the forecast. Lazy-loading cuts initial payload significantly — most visits only need forecast data.

**Alternatives considered**:
- Load everything eagerly: Slow initial page load, wasted DB queries and bandwidth
- Conditional CDN loading: Adds complexity, minimal savings since CDNs are browser-cached after first load
- Declarative `hx-trigger="click"` on tabs: Less control over loading state; `htmx.ajax()` with `data-loaded` guard gives precise one-time fetch behavior

