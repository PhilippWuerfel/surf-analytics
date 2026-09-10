# Conditions And Recommendations

**Last reviewed:** 2026-09-10

## Scope

Environmental data boundaries, time and unit presentation, condition scoring,
and the recommendation behavior currently exposed by the product.

## Conditions

- Measurements are stored in metric units and timestamps in true UTC.
- Spot and surf-log detail is rendered in the spot timezone. Cross-spot lists
  display UTC explicitly.
- Forecast and historical provider data is normalized into the database. Page
  requests read cached data instead of waiting for external providers.
- Stale forecast data triggers an asynchronous refresh while the current cached
  data remains available to the request.
- Weather records are unique per spot, provider source, and timestamp. Tide
  predictions are unique per spot and timestamp.
- Tide extraction requires all 34 named FES2022b ocean constituents with valid
  values before replacing stored constants. Missing, unreadable, malformed or
  partially covered data fails extraction and preserves existing constants and
  predictions; it does not dispatch a new prediction from invalid constants.
- Fully uncovered locations are a per-spot skip, not a dataset-wide failure, and
  also preserve stored data. Already stored constants remain usable without the
  raw dataset.

## Scoring And Recommendations

- Forecast hours are scored against per-user, per-spot condition preferences.
- Configured swell direction, swell size, swell period, wind direction, wind
  speed, and tide dimensions are combined with a weighted geometric mean.
- Missing preference dimensions are omitted and the remaining weights are
  normalized. With no configured dimensions, there is no preference score.
- Physical minimum-swell, minimum-period, and maximum-wind gates penalize
  otherwise favorable preference scores.
- Cross-spot recommendation ranking is not currently exposed. The existing
  recommendation service returns visible spots without applying condition
  scoring; product integration remains future work.

## Related Documentation

- [Data conventions decision](../decisions/data-conventions.md)
- [Weather data decision](../decisions/weather-data.md)
- [Recommendation scoring decision](../decisions/recommendation-scoring.md)
- [Product roadmap](../ROADMAP.md)
