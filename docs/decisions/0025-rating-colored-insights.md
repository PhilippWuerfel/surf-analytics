# ADR 025: Rating-colored unified Insights charts

[Decision index](README.md)

**Date**: 2026-03-16
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Merge sessions and spot checks into unified Insights charts colored by rating bucket instead of by source type. Use a color-blind friendly purple-grey-green palette. Apply the same rating-bucketed stacking to histograms and polar charts. Scatter plots retain source type distinction (circle vs diamond markers) but use rating colors for fills.

**Rating buckets**: favorite (emerald-700 `#047857`), good 4-5 (emerald-500 `#10b981`), neutral 3 (gray-400 `#9ca3af`), poor 1-2 (violet-500 `#8b5cf6`), unrated (blue-500 `#3b82f6`). Favorites override rating — a favorite session always goes into the "favorite" bucket.

**Rationale**: The original chart design separated sessions, favorites, and spot checks into distinct traces (butterfly histograms, step outlines on polar). This created visual complexity without answering the key question: "which conditions produced good vs bad sessions?" Rating-colored stacking directly shows condition quality distribution. Merging sessions + spot checks is valid because both represent observed conditions — the source type distinction matters less than the rating.

Color-blind friendly palette (purple-grey-green) replaces red-amber-green which is indistinguishable for ~8% of users. Unified bar/polar fill colors across swell and wind charts (no more blue vs teal distinction for bars) — only best-range overlays retain the swell=blue / wind=teal convention.

**Key implementation details**:
- `_bin_linear_by_rating()` and `_bin_circular_by_rating()` replace separate bins per source type
- `_collect_log_weather()` uses bulk weather query + binary search (`bisect_left`) instead of N+1 per-entry queries
- Scatter plots include `customdata` for Plotly click-to-navigate (session/check detail)
- Shared HTML legend above all charts (not per-chart Plotly legends)
- JS file renamed from `session-charts.js` to `condition-charts.js`

**Alternatives considered**:
- Butterfly histograms (sessions up, spot checks down): Visually complex, hard to compare magnitudes across the zero line
- Separate charts per source type: Doubles chart count, doesn't show the rating story
- Red-amber-green palette: Not accessible for color-blind users
- Per-chart swell/wind color distinction for fills: Unnecessary — rating is the primary dimension, swell/wind is already separated by chart position
