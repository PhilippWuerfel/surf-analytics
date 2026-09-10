# Weather Data

**Last reviewed:** 2026-09-10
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

## Consequences

- Pages trade immediate provider freshness for stable database-backed reads.
- Provider failures and retries are isolated to tasks.
- Tide extraction needs complete, read-only FES2022b files; daily prediction
  uses stored constants without the raw files or an external tide API.
- The dataset is optional for development that does not exercise extraction.
  Missing or invalid files fail extraction tasks, rather than reporting success
  or replacing valid constants. Unit tests isolate automatic dispatch and test
  extraction with small NetCDF fixtures.
- Production requires a DB-free extraction/prediction check in the worker during
  the existing post-deploy stage. This catches a broken mount or incomplete
  dataset without introducing a service or rollout redesign. See the
  [deployment runbook](../production-deployment-guide.md#fes2022b-tide-model-data).
- PostgreSQL contains both application data and the environmental cache.

## Alternatives

- Synchronous provider calls couple page latency and availability to networks.
- StormGlass-only weather adds limits and cost to the primary forecast path.
- API sea-level samples lacked the resolution and quality required for tides.
