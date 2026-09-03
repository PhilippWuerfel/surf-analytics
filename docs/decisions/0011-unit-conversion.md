# ADR 011: Centralized unit conversion utility

[Decision index](README.md)

**Date**: 2026-03-04
**Status**: Active (updated 2026-03-27)

**Decision**: Create `surfhub/units.py` as the single source of truth for unit type detection, label generation, and conversion. All models use it — no per-model hardcoded conversion logic.

**Rationale**: Originally `SurfSpot.get_as_imperial()` and `WeatherData.get_as_imperial()` had duplicated conversion logic. The utility maps field name substrings to unit types (e.g., "swell_size" → "length" → m→ft), keeping conversion logic in one place.

**Update (2026-03-27)**: Completed migration — `WeatherData.get_as_imperial()` and `WeatherData.get_units()` hardcoded methods removed. All models now delegate to centralized utility. Added wind speed unit override support (`wind_speed_unit` parameter) for per-user wind unit preference (km/h, mph, m/s, knots).

