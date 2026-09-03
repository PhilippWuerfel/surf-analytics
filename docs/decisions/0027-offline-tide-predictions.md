# ADR 027: Offline tide predictions via pyTMD + FES2022b

[Decision index](README.md)

**Date**: 2026-03-17
**Status**: Active (resolves ADR-007 for tide data)

**Decision**: Use pyTMD harmonic model with FES2022b tidal constituent data for tide predictions instead of API-sourced sea level data. Two-phase architecture: (1) one-time extraction of harmonic constants per spot from FES2022b netCDF files, (2) daily prediction from stored constants using pure math.

**Rationale**: API sea level data had two failure modes — hourly resolution missed actual extremes (high tide at 14:23 lost between 14:00 and 15:00), and StormGlass historical `seaLevel` returned near-constant values (ADR-007). Offline harmonic prediction solves both: 10-minute resolution captures exact extreme times, and predictions are pure math with no API dependency.

Memory-safe on 4GB VPS: extraction loads each of 34 FES2022b files individually with geographic subsetting (1.4 MB peak), prediction is pure trig from stored constants (0.4 MB, 0.07s per spot). Worker container has 512M memory limit.

**Key design choices**:
- `TideConstituent` as separate OneToOne model (not JSONField on SurfSpot) — SurfSpot queried with all fields in 18+ places, 2.2KB JSON per spot would bloat every query
- `TidePrediction` model with 10-min resolution (~144 rows/day/spot) — enables smooth frontend curves and precise extreme times
- `post_save` signal on SurfSpot triggers extraction on create or coordinate change
- FES2022b data mounted read-only into worker container only

**Alternatives considered**:
- WorldTides / NOAA CO-OPS APIs: External dependency, rate limits, doesn't cover all Atlantic spots
- pyTMD's built-in `compute.tide_elevations()`: Loads all 34 global grids simultaneously → OOM on 4GB VPS
- Store tide data on SurfSpot model: Bloats every SurfSpot query with 2.2KB of harmonic constants
