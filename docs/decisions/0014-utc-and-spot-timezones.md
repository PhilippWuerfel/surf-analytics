# ADR 014: True UTC storage with spot-local display

[Decision index](README.md)

**Date**: 2026-03-06
**Status**: Active

**Decision**: Store all timestamps in true UTC in the database. Display times in spot-local timezone (derived from coordinates via TimezoneFinder) on spot detail and session detail pages. Show UTC with timezone label ("8:42 AM UTC") in list views.

**Problem**: Three data sources had inconsistent timezone handling:
- OpenMeteo: API returned local time, stored as-if-UTC (offset of 1-2h for European spots)
- StormGlass: Already correct UTC
- Garmin CSV: Exports local time, parser used `timezone.make_aware(dt)` which assumed UTC

This caused weather timelines to misalign with session times, and session times to be 1-2h off from reality.

**Rationale**: UTC as the single storage standard eliminates ambiguity. Spot-local display (not user-local) is correct for surf context — a session in Guethary at 17:00 CEST should show as 17:00 CEST regardless of where the user is viewing it from. Django's `{% timezone %}` template tag handles DST automatically via `zoneinfo`.

**Alternatives considered**:
- Store in spot-local timezone: Ambiguous during DST transitions, complicates cross-spot queries
- Display in user's browser timezone: Wrong for surf context — session times should reflect the location, not the viewer
- Store timezone name per record: Redundant since it's derivable from spot coordinates

