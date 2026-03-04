# Recommendation Experiments Design

Date: 2026-02-28
Status: Experiment (Jupyter prototype before production implementation)
Notebook: `prototypes/analysis/notebooks/20_recommendation_experiments.ipynb`

## Problem

Users manually compare forecast conditions across spots to decide where to surf. We want to automate this: given forecast data, rank spots by how likely the user will have a quality session there.

## Constraints

- No explicit user feedback ("was this recommendation good?") -- must be independent of user input
- Only positive data: we know when the user surfed, not when they chose not to (absence != bad conditions)
- Limited sessions per spot (some spots have 1-2 sessions)
- Spot preferences (swell/wind direction ranges) encode domain knowledge about spot geography

## Approach: Quality-Weighted Condition Similarity

Core idea: compare forecast conditions against weather conditions during past sessions. Sessions where the user had a better time shape the target profile more.

### Input

| Source | Fields | Role |
|--------|--------|------|
| SurfSession | favorite, session_time, longest_wave, total_waves | Session quality signal |
| WeatherData | swell_wave_height/direction/period, secondary_swell_*, wind_speed, wind_direction | Condition vector (8 raw features) |
| SurfSpot | best_swell_direction_min/max, best_wind_direction_min/max | Complementary scoring |

### Session Quality Score

Composite 0-1 score from session data:

| Field | Weight | Signal |
|-------|--------|--------|
| favorite | 0.4 | Explicit user mark (strongest signal) |
| session_time | 0.2 | Longer = enjoying it |
| total_waves | 0.2 | More waves = better conditions |
| longest_wave | 0.2 | Longer wave = better quality |

Min-max normalized per user. Null fields skipped, weights re-normalized. All-null sessions get neutral 0.5.

### Condition Feature Vector

8 raw weather features -> 11-dimensional vector after encoding:

- Scalar: swell_wave_height, swell_wave_period, secondary_swell_wave_height, secondary_swell_wave_period, wind_speed
- Sin/cos encoded: swell_wave_direction, secondary_swell_wave_direction, wind_direction

Direction encoding (`sin(rad), cos(rad)`) handles circular wraparound (355 and 5 are close, not 350 apart). Standard-scaled per spot so no feature dominates distance calculations.

### Spot Preference Sub-Score

For each forecast hour, check if swell/wind directions fall within the spot's preferred ranges. In-range = 1.0, linear decay outside range over 45 degrees to 0.0. Handles wraparound (e.g. 315-45 range). No preference set = neutral 0.5.

Combined: `pref_score = 0.5 * swell_dir_score + 0.5 * wind_dir_score`

## Two Scoring Approaches

Both share the same data pipeline. They differ in how they match forecast to session history.

### Approach A: Weighted Condition Centroid

Per spot: compute a quality-weighted centroid of all session condition vectors. For each forecast hour, score by Euclidean distance to centroid (exponential decay to 0-1 similarity).

- Pro: works with 1-2 sessions
- Con: single centroid can't represent multiple "sweet spots" (good at small clean AND big messy)

### Approach B: K-Nearest Session Similarity (KNN)

Per spot + forecast hour: find K most similar past sessions by condition vector distance. Score = inverse-distance-weighted average quality of those K neighbors.

- Pro: captures multiple sweet spots, naturally explains recommendations
- Con: needs more sessions per spot, K selection matters
- K capped at n_sessions per spot (degrades gracefully)

### Combined Score

```
final_score = alpha * approach_score + (1 - alpha) * spot_preference_score
```

Starting alpha = 0.7 (session history dominant, preferences complementary).

## Output

Three views from the same scoring:

1. **Per spot**: best forecast hours with scores
2. **Per region**: avg/max of spot scores within region
3. **Global ranking**: all spots sorted best to worst

## Wind: Current Limitation & Future Enhancement

### Current state
Raw wind_speed + wind_direction as independent features. The similarity approach still learns useful patterns (if user always surfs spot X with E wind, E wind scores high) but doesn't capture the surf-specific concept of onshore/offshore.

### Why onshore/offshore matters
- Offshore wind (from land to sea) holds up wave faces, cleans surf
- Onshore wind (from sea to land) chops up waves
- At low wind speed (<10 km/h), direction barely matters (glassy)
- At high speed, onshore vs offshore is the dominant quality factor

### What's needed: coastline orientation
To classify wind as onshore/offshore, need to know which direction each spot faces toward the ocean.

Three approaches (simple to complex):

1. **Manual `spot_facing_direction` field** (recommended first step)
   - Single float (0-360) on SurfSpot model
   - User fills once per spot, can eyeball from map
   - Could pre-fill from swell preference midpoint as initial guess

2. **Derive from swell preferences**
   - Midpoint of best_swell_direction_min/max as proxy
   - Works for simple coastlines, unreliable for bays/headlands

3. **Coastline geometry from OpenStreetMap**
   - Download coastline shapefiles, find nearest segment per spot
   - Compute normal vector = facing direction
   - Most accurate but complex (shapely, geopandas, osmnx)
   - Edge cases: bays, headlands, islands

### Classification once facing direction is known

```
relative_angle = angular_distance(wind_direction, spot_facing_direction)

0-30:    Offshore
30-60:   Cross-offshore
60-120:  Cross-shore / Side-shore
120-150: Cross-onshore
150-180: Onshore

wind_quality = wind_speed * cos(relative_angle)
# positive = onshore (bad), negative = offshore (good)
# near zero at low speed regardless of direction
```

Display as human-readable labels using 8-point compass: "Light offshore from E", "Strong cross-shore from NW".

## Experiment Parameters

| Parameter | Default | Range | Purpose |
|-----------|---------|-------|---------|
| Quality weights | fav=0.4, time/waves/wave=0.2 | Any summing to 1 | Session quality emphasis |
| alpha | 0.7 | 0-1 | Session vs preference balance |
| K (KNN) | 5 | 1-10 | Number of neighbors |
| decay_width | 45 | 15-90 | Preference tolerance in degrees |

## Decision: What to Build in Production

Depends on experiment findings:

| Finding | Action |
|---------|--------|
| Approaches agree | Use Centroid (simpler) in `SpotRecommendationService` |
| KNN clearly better | Use KNN with Centroid fallback for low-session spots |
| Neither useful | Investigate data quality before building scoring engine |
| Both useful | KNN primary, Centroid for spots with <3 sessions |

Production path: results from this experiment inform the Phase 2 `SpotConditionScore` model and `calculate_spot_scores` Celery task defined in `docs/roadmap.md`.

## Data Scale (current)

- 83 spots, 293 sessions, 128K weather records
- Sessions per spot varies widely (some spots have 1, some have 20+)
- Weather from Open-Meteo (forecast) and StormGlass (historical)
