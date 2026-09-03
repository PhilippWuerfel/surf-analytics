# ADR 026: Condition scoring with geometric weighted mean and auto-derive preferences

[Decision index](README.md)

**Date**: 2026-03-17
**Status**: Active

**Decision**: Score hourly forecast conditions against user preferences using a geometric weighted mean. Each dimension (swell direction, swell size, swell period, wind direction, wind speed, tide) gets a 0-1 sub-score and a user-configurable weight (stored as 0-100 percentages on `UserSurfSpotPreferences`). `DEFAULT_WEIGHTS` in `scoring.py` is the single source of truth for weight defaults. Model fields use static literals matching these defaults but are not the canonical source.

User preferences support three interaction modes:
1. **Auto-suggest**: `derive_spot_preferences()` calculates P25-P75 ranges from positive session weather data, populates the edit form in-memory as a suggestion (not persisted until user saves)
2. **Auto-derive (flags ON)**: Inputs disabled in UI. On save, server writes derived ranges / default weights server-side, ignoring missing POST data from disabled inputs. Celery tasks (`derive_all_preferences`, `derive_all_weights`) periodically refresh opted-in preferences
3. **Manual (flags OFF)**: User edits freely, values read from POST on save

**Rationale**: Geometric mean naturally handles dimensions where any single bad score (e.g. onshore wind) should tank the overall rating, unlike arithmetic mean which averages it away. Server-side reset on auto-derive save solves the HTML `disabled` inputs not POSTing — the server doesn't rely on form data when auto-derive is ON.

**Alternatives considered**:
- Arithmetic weighted mean: Over-rewards mediocre conditions, doesn't penalize one bad dimension enough
- Remove disabled inputs entirely: Loses the UX signal that fields are system-managed
- Client-side hidden inputs for disabled fields: Fragile, duplicates state between visible and hidden inputs
