# Smart Recommendations — Incremental Implementation Plan

Date: 2026-03-15 (updated 2026-03-16)
Status: In progress — Step 1 complete

## Context

Phase 2 of the roadmap. Four Jupyter notebooks (NB20-23) validated a three-layer scoring system. The analytics layer is built (session-weather matching, preference derivation, distribution charts, session stats). The scoring and recommendation layer is entirely missing — `SpotRecommendationService` is a stub. Home and Plan pages have placeholders.

This plan builds the recommendation system incrementally. Each step is a self-contained, testable feature.

---

## Step 1: Spot Checks in Insights [COMPLETE]

All sub-steps done. Committed in `ab6d3a3` on `mvp-recommendation`.

### 1a — Include spot checks in `_collect_log_weather` [DONE]

Renamed `_collect_log_weather` -> `_collect_log_weather`. Matches both `SurfSession` and `SurfSpotCheck` to nearest `WeatherData`. Each result dict includes `id`, `source_type`, `favorite`, `surf_condition_rating`.

**Performance fix**: Replaced N+1 per-entry weather queries with a single bulk query + `bisect_left` binary search for nearest match.

### 1b — Unified rating-colored charts [DONE]

Evolved significantly from the original plan during implementation:

- **Original plan**: Add spot check trace alongside session/fav traces (3 series per chart)
- **Final design**: Merge all entries into unified stacked charts colored by rating bucket (favorite/good/neutral/poor/unrated). See ADR-025.
- **Color palette**: Switched to color-blind friendly purple-grey-green (not red-amber-green as originally planned)
- **Histograms**: Combined stacked bars (not butterfly layout)
- **Polar**: Stacked barpolar by rating bucket (not step outlines)
- **Scatter**: Rating-colored with source type distinction via marker shape. Clickable — navigates to detail page.
- **Legend**: Shared HTML legend (not per-chart Plotly legends)
- **File rename**: `condition-charts.js` -> `condition-charts.js`
- **Unified fill colors**: No swell-blue vs wind-teal distinction for bar fills — only best-range overlays retain that convention

### 1c — Spot checks in preference derivation [DONE]

`_is_positive_observation()` filter: sessions positive if unrated or `surf_condition_rating >= 4` (rated <= 3 excluded), spot checks only if `surf_condition_rating >= 4`.

### 1e — Required rating on spot check form [DONE]

Form-level validation in `SurfSpotCheckForm`.

---

## Step 2: Spot Preference Scoring (Layer 2)

The simplest scoring layer — no session history needed, just compare forecast hours against `UserSurfSpotPreferences` ranges. This is the foundation all other scoring builds on.

### 2a — Scoring functions

New file `surf/services/scoring.py` with pure functions, no Django imports beyond models.

```
direction_score(value, range_min, range_max, sigma=30) -> float  # Gaussian decay, handles wraparound
range_score(value, range_min, range_max) -> float                # linear decay outside range
preference_score(weather_row, prefs) -> float                    # weighted combination of 5 dimensions
```

Dimension weights (from NB21):
- Swell direction: 0.25
- Swell size: 0.20
- Swell period: 0.15
- Wind direction: 0.22
- Wind speed: 0.18

Returns 0.0-1.0. Returns `None` if no preferences set (all fields null).

Fallback: if `UserSurfSpotPreferences` has nulls but `SurfSpotSessionStats` exists, use session stats ranges (avg_min/avg_max) as substitute. If neither exists, return `None`.

**Files**: `surf/services/scoring.py` (new), `surf/services/__init__.py` (export)

**Test**: unit tests for `direction_score` (wraparound cases), `range_score` (in-range, out-of-range, edge), `preference_score` (full prefs, partial prefs, stats fallback, no data).

### 2b — Score on Forecast tab

Show preference score per forecast hour on the existing forecast visualization. Users see immediately which hours match their preferences.

**Approach**: Add `pref_scores` array to the `serialize_forecast_day()` output. Each hour gets a 0-1 score (or null). The `conditionsViz` Alpine component renders a color-coded bar or background tint on the time slider.

**Files**:
- `surf/services/forecast.py` — call `preference_score()` per hour, include in serialized output
- `surf/services/scoring.py` — already built in 2a
- `theme/static_src/src/js/conditions-viz.js` — render score indicator (color gradient on time slider track, or small score badge per hour)
- `surf/templates/surf/includes/forecast_day_partial.html` — if needed

**Visualization options** (pick one, iterate):
1. **Time slider track color**: green-to-red gradient behind the slider based on score
2. **Score sparkline**: small bar chart below the time slider showing score per hour
3. **Hour badge**: small colored dot on each hour mark

**Test**: manual — set preferences on a spot, view forecast, verify hours within preferences score high.

### 2c — Score explanation on Insights tab

Show what the preference score means for this spot. Per-dimension breakdown: "Swell direction: 0.85, Wind speed: 0.42, ..."

Add a "Scoring" section to insights (below charts, above stats) that shows:
- Current preference completeness (X of 5 dimensions configured)
- If forecast data exists: "Right now" score with per-dimension breakdown
- Hint explaining what each dimension means

**Files**: `surf/services/analytics.py` (add to insights context), `surf/templates/surf/includes/insights_tab_partial.html`

**Test**: manual — verify score breakdown renders, matches forecast tab scores.

---

## Step 3: Baseline Surfability Scoring (Layer 3)

Independent of user data. Answers: "Is it actually surfable?"

### 3a — Scoring function

Add to `surf/services/scoring.py`:

```
baseline_surfability(swell_height, swell_period, wind_speed) -> float
```

From NB21:
- Swell height: 0 below 0.5m, ramp to 1.0 at sweet spot (0.5-3m), decay above 3m
- Swell period: 0.2 below 6s, ramp to 1.0 at 8-14s, 1.0 above 14s
- Wind speed: 1.0 below 10 km/h, linear decay to 0.0 at 35 km/h

Returns 0.0-1.0. Always computable (no user data needed).

**Files**: `surf/services/scoring.py`

**Test**: unit tests with edge values.

### 3b — Combine with preference score on Forecast tab

Introduce combined score: `total = W_PREF * pref_score + W_BASELINE * baseline_score`

Initial weights: `W_PREF=0.60, W_BASELINE=0.40` (without session scoring, preference gets more weight).

When preference score is `None` (no prefs set), fall back to baseline only.

Update forecast serialization to include `total_scores` alongside `pref_scores`.

**Files**: `surf/services/scoring.py` (combine function), `surf/services/forecast.py`, `conditions-viz.js`

**Test**: verify combined score on forecast. Spot with no prefs shows baseline only. Spot with prefs shows blend.

### 3c — Update Insights scoring section

Show both layers in the breakdown. User sees which score comes from preferences vs baseline surfability.

---

## Step 4: Session-Condition Scoring (Layer 1)

The most complex layer. Requires sufficient session history.

### 4a — Session quality score

Add to `surf/services/scoring.py`:

```
compute_session_quality(session) -> float
```

Weights (from NB21/NB23):
- favorite: 0.30
- session_time: 0.20
- total_waves: 0.15
- longest_wave: 0.10
- surf_distance: 0.15
- max_speed: 0.10

Min-max normalize per user (across all their sessions). Null fields: re-normalize remaining weights. All null: return 0.5.

**Files**: `surf/services/scoring.py`

**Test**: unit tests with various field combinations, null handling, normalization.

### 4b — Centroid computation

```
build_spot_centroid(spot, user) -> dict | None
```

- Collect session-weather pairs (reuse `_collect_log_weather`)
- Build 11-dim feature vectors (5 scalar + 6 sin/cos direction)
- StandardScaler fit on session features
- Quality-weighted centroid = weighted average
- Store scaler params + centroid vector
- Return None if < `MIN_SESSIONS_FOR_CENTROID` (5) sessions

```
centroid_score(weather_row, centroid_data) -> float
```

- Scale forecast hour features using stored scaler
- Euclidean distance to centroid
- Gaussian decay: `exp(-d^2 / (2 * sigma^2))`, sigma = median session distance

**Files**: `surf/services/scoring.py`

**Note**: no numpy/sklearn dependency — implement StandardScaler math manually (mean/std) and Euclidean distance with math.sqrt. Keep it pure Python for now.

**Test**: unit tests with known vectors, verify distance calculations, decay curve.

### 4c — Three-layer combined score

```
score_forecast_hour(weather_row, prefs, centroid_data, session_stats) -> dict
```

Returns: `{total, session_score, pref_score, baseline_score}`

Weights: `W_SESSION=0.40, W_PREFERENCE=0.35, W_BASELINE=0.25`

Graceful degradation:
- All three layers available: full weighted score
- No centroid (few sessions): `W_PREF=0.60, W_BASELINE=0.40` (same as Step 3b)
- No prefs and no centroid: baseline only
- This means the score improves as users add data — built-in progression

Update forecast tab to show the full combined score.

**Files**: `surf/services/scoring.py`, `surf/services/forecast.py`, `conditions-viz.js`

**Test**: unit tests for all degradation paths. Manual test on spots with varying data richness.

### 4d — Insights: session quality + centroid visualization

- Show quality score per session in a table or mini chart
- Show centroid position on swell scatter chart (highlighted point = "your ideal")
- Hint: "Based on X sessions. Log more sessions to improve accuracy."

**Files**: `surf/services/analytics.py`, `insights_tab_partial.html`, `condition-charts.js`

### 4e — Insights: user controls for scoring

Allow users to understand and influence the scoring on the Insights tab:

- Toggle layers on/off (Alpine.js state, stored in `UserSurfSpotPreferences` or just client-side for now)
- Show weight sliders? Probably not yet — start with on/off toggles
- "Why this score?" expandable per dimension

Decision: keep it simple first. Show the breakdown, explain each layer with hints. Toggles in a later iteration if users want them.

---

## Step 5: Cross-Spot Recommendations

Once scoring works per-spot (Steps 2-4), aggregate across spots.

### 5a — Today's recommendations on Home

Replace "Personalized Recommendations" placeholder.

New service function:
```
get_today_recommendations(user, limit=5) -> list[dict]
```

- Get all user's visible spots with forecasts
- Score remaining daylight hours (use sunrise/sunset from `astral` or forecast data)
- Rank spots by best score in remaining hours
- Return: spot name, best score, best hour, key conditions

**Files**: `surf/services/recommendations.py` (replace stub), `surf/views.py` (home view), `surf/templates/surf/home.html`

HTMX lazy-load the recommendation section (can be slow on first compute).

**Test**: functional test — user with spots + forecasts + prefs gets ranked results.

### 5b — Best Windows on Home

Replace "Best Windows Next 3 Days" placeholder.

```
get_best_windows(user, days=3) -> list[dict]
```

- For each spot: find consecutive hours where `total_score >= 0.6`
- Minimum window: 2 hours
- Return sorted by best_score: spot, start_time, end_time, avg_score, conditions summary

**Files**: `surf/services/recommendations.py`, `surf/views.py`, `surf/templates/surf/home.html`

**Test**: unit test for window detection logic.

### 5c — Plan page: Forecast Outlook

Replace Plan placeholder with a multi-spot forecast comparison.

**Name**: "Surf Outlook" or "Forecast Outlook" (better than "Trip Planner" for now — it's forecast-based, not trip-based yet)

**Features**:
- Day selector: "Next N days" (1-7, default 3, flexible as user requested)
- Shows top-scored spots per day with hourly score heatmap
- Click spot to jump to its forecast tab for that day
- No distance tiers yet (add when user location field exists)

**Files**: `surf/views.py` (plan view), `surf/templates/surf/plan.html`, new partial for day comparison, `surf/services/recommendations.py`

**Test**: manual — verify multi-spot comparison renders with scores.

---

## Backlog (not in scope, noted for future)

- **Distance tiers**: requires user location field on `CustomUser`. Add when Plan page proves useful.
- **Celery pre-computation**: measure on-the-fly scoring latency first. If >500ms per spot, add `SpotConditionScore` model + Celery task chained after `update_spot_forecasts`.
- **Onshore/offshore wind**: needs `spot_facing_direction` field. Significant UX + scoring enhancement, separate plan.
- **KNN scoring**: alternative to centroid for data-rich spots. Build after centroid proves useful.
- **User ratings integration**: `crowd_rating` and `personal_rating` still sparsely populated. `surf_condition_rating` now required on spot check form (Step 1e). When more data accumulates, feed ratings into quality score.
- **Crowd rating patterns**: analyze crowd_rating by day-of-week, season. Requires sufficient data density (dozens of observations per spot).
- **Seasonality / historical patterns**: Phase 4, requires aggregated `WeatherData` by month.
- **Score layer toggles in Insights**: let users activate/deactivate layers, adjust weights. Build if users request it.

---

## Implementation Order Summary

| Step | Feature | Depends on | Testable as | Status |
|------|---------|-----------|-------------|--------|
| 1a | Spot checks in `_collect_log_weather` | — | Unit test | DONE |
| 1b | Rating-colored unified charts | 1a | Visual on real data | DONE |
| 1c | Spot checks in preference derivation (rating >= 4) | 1a | Unit test | DONE |
| 1e | `surf_condition_rating` required on spot check form | — | Manual | DONE |
| 2a | Preference scoring functions | — | Unit tests | |
| 2b | Score on Forecast tab | 2a | Visual on real data | |
| 2c | Score explanation on Insights | 2a | Visual | |
| 3a | Baseline surfability function | — | Unit tests | |
| 3b | Combined score on Forecast | 2a, 3a | Visual on real data | |
| 3c | Insights scoring update | 2c, 3a | Visual | |
| 4a | Session quality score | — | Unit tests | |
| 4b | Centroid computation | 4a, reuses analytics | Unit tests | |
| 4c | Three-layer combined score | 2a, 3a, 4b | Unit tests + visual | |
| 4d | Centroid on Insights charts | 4b | Visual | |
| 4e | Insights scoring controls | 4c | Visual | |
| 5a | Today recommendations (Home) | 4c | Functional test | |
| 5b | Best windows (Home) | 4c | Unit + functional | |
| 5c | Plan page: Forecast Outlook | 4c | Visual + functional | |

Step 2a is the next starting point (independent of completed Step 1).

### Lessons from Step 1

- **N+1 queries matter**: `_collect_log_weather` with per-entry DB queries made Insights tab unusable (~5s load). Bulk query + `bisect_left` binary search fixed it. Same pattern should apply to any future scoring that iterates over entries.
- **Rating > source type for visualization**: Original plan distinguished sessions vs spot checks as separate traces. During implementation, rating-bucketed stacking proved more useful — it directly answers "which conditions are good?" The source type distinction is preserved only in scatter plots (marker shape) where individual entry identity matters.
- **Color-blind accessibility is non-negotiable**: Red-amber-green palette was initially planned. Switched to purple-grey-green during implementation. Should be considered upfront for any new color encoding (e.g., score heatmaps in Step 2b).
- **URL namespacing**: Django URL reversal in templates must use `surf:` namespace prefix. Missing it causes `NoReverseMatch` errors that silently break HTMX partial responses.
- **Chart JS file naming**: Renamed `session-charts.js` to `condition-charts.js` to reflect that charts now cover both sessions and spot checks. File references in templates and docs must be updated together.

---

## Files Overview

| File | Action | Steps | Status |
|------|--------|-------|--------|
| `surf/services/scoring.py` | **New** | 2a, 3a, 4a, 4b, 4c | |
| `surf/services/analytics.py` | Edit | ~~1a, 1b, 1c~~, 2c, 3c, 4d | Step 1 done |
| `surf/services/forecast.py` | Edit | 2b, 3b, 4c | |
| `surf/services/recommendations.py` | Replace | 5a, 5b, 5c | |
| `surf/services/__init__.py` | Edit | 2a (export) | |
| `surf/views.py` | Edit | 5a, 5b, 5c | |
| `surf/forms.py` | Edit | ~~1e~~ | Done |
| `surf/templates/surf/home.html` | Edit | 5a, 5b | |
| `surf/templates/surf/plan.html` | Edit | 5c | |
| `surf/templates/surf/includes/insights_tab_partial.html` | Edit | ~~1b~~, 2c, 3c, 4d, 4e | Step 1 done |
| `surf/templates/surf/includes/forecast_day_partial.html` | Edit | 2b, 3b | |
| `theme/static_src/js/condition-charts.js` | Edit | ~~1b~~, 4d | Step 1 done (renamed from session-charts.js) |
| `theme/static_src/src/js/conditions-viz.js` | Edit | 2b, 3b | |
| `surf/tests/test_scoring.py` | **New** | 2a, 3a, 4a, 4b, 4c | |
| `surf/tests/test_recommendations.py` | **New** | 5a, 5b | |
| `surf/tests/test_existing.py` | Edit | ~~1b~~ | Step 1 done |
| `surf/tests/test_analytics_collect.py` | Edit | ~~1a~~ | Step 1 done |
| `surf/tests/conftest.py` | Edit | ~~1a~~ | Step 1 done |

---

## Verification

Each step:
1. Run `pytest .` — all existing + new tests pass
2. `uv run ruff format . && uv run ruff check .` — clean
3. Manual verification on real data via the running app
4. For scoring steps: compare output against notebook results on same data points
</content>
</invoke>