# ADR 019: Today's Forecast interactive visualization (Phase 3)

[Decision index](README.md)

**Date**: 2026-03-13
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Replace the Today's Forecast tab content (text grid + Leaflet map + 24 expandable hourly rows) with three interconnected SVG visualizations driven by Alpine.js: a time slider with tide curve, an SVG compass with direction arrows and value labels, and sparkline day overview charts. All data serialized as JSON on page load — no server round-trips on interaction.

**Components**:
- **Time slider**: Draggable sun on a daylight arc shaped by tide (sea_level). Night regions grayed out. Snaps to whole hours. Shows air temp + sea level at selected hour.
- **SVG compass**: Direction arrows for primary swell, secondary swell, and wind. Best-range wedges from user preferences. Multi-line value labels (height/period for swell, speed/gusts for wind) with collision avoidance for close angles.
- **Sparkline day overview**: 6 horizontal sparkline charts (swell height/period, 2nd swell height/period, wind speed, gusts) with best-range highlight bands and cursor-linked value dots.
- **Data layer**: `serialize_forecast_day()` in `surf/services/forecast.py` serializes hourly WeatherData + user preferences + sun times. Alpine.js `$watch('sliderHour')` triggers reactive updates across all three visualizations.

**Rationale**: The previous layout was a wall of raw numbers requiring mental parsing. Direction values in degrees are meaningless without a compass. The time slider lets users scrub through the day's forecast intuitively, and sparklines show trends at a glance. Removing the per-spot Leaflet map reduces page weight (the map is already available on the Map nav page and Insights tab).

**Alternatives considered**:
- Plotly scatterpolar for compass: Evaluated alongside SVG. SVG chosen for smaller bundle, faster updates, and full styling control
- Chart.js / Plotly for sparklines: Overkill for simple line + area charts. Raw SVG with Catmull-Rom smoothing is ~50 lines
- Keep Leaflet map on Today tab: Redundant with Map page and Insights tab

**File**: `theme/static_src/js/conditions-viz.js` (~550 lines, Alpine.js component)

