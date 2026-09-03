# ADR 007: StormGlass historical tide data quality

[Decision index](README.md)

**Date**: 2026-02-28
**Status**: Resolved by ADR-027

**Decision**: Acknowledged that StormGlass historical tide/sea level data is unreliable. Tracking for future resolution.

**Problem**: Historical data fetched from StormGlass has inaccurate tide information. The `sea_level` field from StormGlass is mapped to both `WeatherData.sea_level` and `WeatherData.sea_level_height_msl`, which may represent different datums (chart datum vs mean sea level).

**Resolution**: ADR-027 introduced offline tide predictions via pyTMD + FES2022b, replacing API-sourced sea level data with harmonic-model predictions at 10-minute resolution.

