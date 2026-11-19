# Weather Data

**Last reviewed:** 2026-11-14
**Status:** Accepted

## Context

Forecast pages need predictable latency and must remain useful when external
providers are slow or unavailable. Historical conditions and precise tides have
different source and resolution requirements from forecasts.

## Decision

Use Open-Meteo for forecasts and StormGlass for historical conditions. Normalize
provider responses into PostgreSQL `WeatherData`; request paths read the cache
rather than calling providers directly.

Celery performs provider work asynchronously. Periodic forecast refreshes fan
out into staggered per-spot tasks. Generate tides locally from per-spot FES2022b
harmonic constituents through pyTMD and store ten-minute predictions.

Tide constituent extraction:

- Each FES2022b constituent file is opened on its own and cropped to 1° around
  the spot before interpolation. pyTMD's own readers load the global grids (one
  file is about 470 MB in memory without dask), which does not fit the 512 MB
  celery worker limit; the crop keeps extraction at a few MB.
- The complex constant `amplitude * exp(-i * phase)` is interpolated bilinearly
  through its real and imaginary parts, as pyTMD does. Interpolating amplitude
  and phase separately is wrong where neighbouring phases straddle 359°/0°:
  the averaged phase lands near 180° and flips the constituent (#146; up to
  15 cm in predicted height at Hvide Sande and 8 cm at Playa de Laredo).
- Cells without data are left out of the interpolation and the weights of the
  valid neighbours renormalised. FES marks some such cells with amplitude and
  phase 0 instead of NaN; pyTMD masks them too. Counted as real zeros, an
  isolated fill cell roughly halved the tide range at Hvide Sande (#151). A
  constituent is skipped only when none of the four neighbouring cells is valid.
  Renormalised weights stay closer to the surrounding grid than pyTMD's
  optional nearest-neighbour extrapolation and need no cutoff.
- Prediction uses `corrections="OTIS"` without minor-constituent inference.
  Switching to `corrections="FES"` or `infer_minor` changes heights by up to
  about 8 cm at Ericeira and needs its own evaluation.
- Predictions are derived data: storing new constituents for a spot replaces
  all of its stored predictions. The next eight days are recomputed at once;
  past session and spot-check dates return with the daily backfill.

## Consequences

- Pages trade immediate provider freshness for stable database-backed reads.
- Provider failures and retries are isolated to tasks.
- Tide extraction needs optional, read-only FES2022b files; daily prediction
  then runs without an external tide API.
- After an extraction change, re-extracting all spots and running the backfill
  corrects every stored tide value; `verify_tide_predictions` confirms it.
- PostgreSQL contains both application data and the environmental cache.

## Alternatives

- Synchronous provider calls couple page latency and availability to networks.
- StormGlass-only weather adds limits and cost to the primary forecast path.
- API sea-level samples lacked the resolution and quality required for tides.
