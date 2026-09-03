# ADR 003: Open-Meteo as primary forecast API

[Decision index](README.md)

**Date**: 2025
**Status**: Active

**Decision**: Use Open-Meteo Marine API + Weather API for forecast data. Use StormGlass as secondary for historical data only.

**Rationale**: Open-Meteo is free with no API key required, has good marine data coverage (wave height, swell, wind wave, sea surface temperature), and supports up to 16-day forecasts. This removes cost and rate-limit concerns for the core forecast feature.

**Alternatives considered**:
- StormGlass only: Rate-limited, paid beyond free tier, but has better historical data
- Surfline API: Proprietary, no public API
- NOAA/Copernicus direct: Raw data requires significant processing

**Trade-off**: Open-Meteo doesn't support historical data requests, so StormGlass is still needed for fetching past conditions for sessions. StormGlass historical tide data has known quality issues (see ADR-007).

