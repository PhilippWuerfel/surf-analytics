# Session Condition Distribution Charts on Spot Insights Tab

## Context

Replace the "Historical analysis coming soon" placeholder on the spot detail Insights tab with interactive charts showing session condition distributions — histograms, polar bar charts (wind rose), and scatter plots — adapted for web/mobile.

## Chart Library: Plotly.js

- **plotly.js full** bundle via CDN (basic bundle lacks `barpolar`)
- Native `barpolar` trace for wind rose wedge bars
- `bar` trace for histograms, `scatter` for scatter plots
- Built-in responsive behavior (`responsive: true`), touch-friendly
- `config: {displayModeBar: false}` for clean appearance
- CDN loaded via `{% include "includes/plotly_cdn.html" %}`, only when `chart_data` exists

## Charts (6 total, 2-column grid on desktop, 1-column on mobile)

| Chart | Plotly Type | Data | Best_* Overlay |
|-------|------------|------|----------------|
| Swell Height | `bar` (histogram) | all (blue) + favorites (amber outline) | Red dashed vertical lines + fill at best_swell_size_min/max |
| Swell Direction | `barpolar` | all (blue wedges) + favorites (amber step outline) | Red shaded arc for best_swell_direction range |
| Swell Height vs Period | `scatter` | all dots (blue) + fav dots (amber diamond) | Red dashed rectangle for 2D best range |
| Wind Speed | `bar` (histogram) | all (teal) + favorites (amber outline) | Red dashed vertical lines at best_wind_speed_min/max |
| Wind Gust | `bar` (histogram) | all (teal) + favorites (amber outline) | None (no best_* field) |
| Wind Direction | `barpolar` | all (teal wedges) + favorites (amber step outline) | Red shaded arc for best_wind_direction range |

## Design Decisions

- **Nearest record, not mean**: Each session is matched to the single closest weather record within `_MAX_MATCH_HOURS` (2h). This matches the notebook's `merge_asof(direction="nearest")` approach and avoids circular averaging artifacts on direction data.
- **36 sectors (10°)** for polar charts, matching the notebook's `np.linspace(0, 2π, 37)`. Originally 16 sectors (22.5°) but this was too coarse and concentrated values.
- **Favorites as step outline** (`scatterpolar` lines) on polar charts, not overlaid bars. Overlaid `barpolar` bars had misleading radii.
- **Best range as filled arc** (`scatterpolar` fill-to-self) on polar charts, handles 360° wraparound.
- **Hover disabled** on histograms and polar charts (bin centers are self-explanatory). Hover enabled on scatter plot only (shows actual session values).
- **CDN includes centralized** in `templates/includes/leaflet_cdn.html` and `templates/includes/plotly_cdn.html`. Leaflet removed from `base.html` and loaded only on pages that need it via `{% block extra_head %}`.

## Colors (light theme)

- **All sessions (swell)**: `rgba(59, 130, 246, 0.6)` (blue-500)
- **All sessions (wind)**: `rgba(20, 184, 166, 0.6)` (teal-500)
- **Favorites**: `rgba(245, 158, 11, 0.85)` (amber-500)
- **Best_* range**: `rgba(239, 68, 68, 0.7)` dashed lines, `rgba(239, 68, 68, 0.1)` fill
- **Chart background**: transparent

## Data Flow

### 1. Service — `surf/services.py`

`get_session_condition_chart_data(spot, user)`:

- Query sessions: `spot.sessions.filter(user=user)`
- For each session, find nearest WeatherData record within `_MAX_MATCH_HOURS` (2h)
- Collect values for: `swell_wave_height`, `swell_wave_direction`, `swell_wave_period`, `wind_speed`, `wind_direction`, `gust`
- Track `favorite` status per session
- Bin directions into 36 sectors (10° each) via `_bin_circular()`
- Bin scalar values into 10 equal-width bins via `_bin_linear()`
- Return raw (x, y) points for scatter plot (height vs period)
- Attach spot's `best_*` values for overlay annotations
- Return `None` if no sessions have weather data

Return structure:
```python
{
    "swell_height": {"bin_centers": [...], "all_counts": [...], "fav_counts": [...],
                     "best_min": float|None, "best_max": float|None, "unit": "m"},
    "swell_direction": {"angles": [0, 10, 20, ...],
                        "all_counts": [...], "fav_counts": [...],
                        "best_min": float|None, "best_max": float|None},
    "swell_scatter": {"all_x": [...], "all_y": [...], "fav_x": [...], "fav_y": [...],
                      "best_rect": {"x_min":..,"x_max":..,"y_min":..,"y_max":..}|None,
                      "x_label": "Period (s)", "y_label": "Height (m)"},
    "wind_speed": { ... same as swell_height ... },
    "wind_gust": { ... same but no best_min/max ... },
    "wind_direction": { ... same as swell_direction ... },
    "session_count": int,
    "fav_count": int,
}
```

### 2. View — `surf/views.py`

In `spot_detail`, add `chart_data` to context:
```python
chart_data = get_session_condition_chart_data(spot, request.user)
context["chart_data"] = chart_data
```

### 3. Template — `surf/templates/surf/spot_detail.html`

- `{% block extra_head %}` loads Leaflet and Plotly CDN includes
- `{% if chart_data %}` — chart grid; `{% else %}` — fallback message
- 2x3 grid (`grid grid-cols-1 lg:grid-cols-2 gap-6`)
- Data embedded via `{{ chart_data|json_script:"chart-data" }}`
- Lazy init via MutationObserver when Insights tab becomes visible

### 4. JavaScript — `theme/static/js/session-charts.js`

- `initSessionCharts()` — reads JSON, calls chart creators
- `createHistogram(elementId, data, fillColor, borderColor)` — bar chart, hover disabled
- `createPolarChart(elementId, data, fillColor, borderColor)` — barpolar + step outline + arc
- `createScatterChart(elementId, data)` — scatter with hover enabled
- `_buildPolarStepOutline(angles, counts, sectorWidth)` — favorites step outline
- `_buildArcTrace(minDeg, maxDeg, rMax)` — best_* direction arc with wraparound

Legend: horizontal, above chart. Polar charts use explicit `y: 1.08` + `margin.t: 60` to avoid overlap.

## Files Modified

| File | Change |
|------|--------|
| `services/surfhub/surf/services.py` | `get_session_condition_chart_data()`, `_collect_session_weather()`, `_bin_linear()`, `_bin_circular()`, `_mean_angle()` |
| `services/surfhub/surf/views.py` | Call chart service in `spot_detail`, add `chart_data` to context |
| `services/surfhub/surf/templates/surf/spot_detail.html` | Chart containers, Plotly/Leaflet CDN includes, lazy init |
| `services/surfhub/surf/templates/surf/spot_create.html` | Leaflet CDN via include |
| `services/surfhub/surf/templates/surf/spot_edit.html` | Leaflet CDN via include |
| `services/surfhub/surf/templates/surf/spot_map.html` | Leaflet CDN via include |
| `services/surfhub/templates/base.html` | Added `{% block extra_head %}`, removed global Leaflet CDN |
| `services/surfhub/templates/includes/leaflet_cdn.html` | **New**: centralized Leaflet CDN include |
| `services/surfhub/templates/includes/plotly_cdn.html` | **New**: centralized Plotly CDN include |
| `services/surfhub/theme/static/js/session-charts.js` | **New**: Plotly chart rendering |
| `services/surfhub/surf/tests.py` | Tests for `_bin_circular`, `_bin_linear`, `_mean_angle`, `get_session_condition_chart_data` |

No migrations. No new URLs. No new Python dependencies.

## Known Limitation

The chart data uses the **nearest single weather record** per session, while `SurfSpotSessionStats` uses **all hourly records** during session windows. This means the stats may show a wider range (e.g. wind direction 27°–217°) than what appears in the charts. This is intentional — the chart approach is more representative of actual conditions at session time.
