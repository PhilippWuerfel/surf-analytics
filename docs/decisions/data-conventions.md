# Data Conventions

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

Environmental providers and user imports use different units and local-time
assumptions. Mixing representations caused duplicated conversion logic and
timestamp offsets.

## Decision

Store measurements in metric units and timestamps as true UTC. Centralize unit
conversion and labels in `surfhub/units.py`. Convert local ingestion timestamps
with the surf-spot timezone before saving.

Render spot and session detail in the spot timezone. Render cross-spot list
times in UTC with an explicit label.

## Consequences

- Persistence and queries use one unit and time basis.
- User unit preferences affect presentation, not stored values.
- Spot coordinates determine contextual local time and daylight-saving behavior.

## Alternatives

- Storing user-selected units complicates comparison and conversion.
- Storing naive or spot-local timestamps is ambiguous across daylight-saving
  transitions.
- Browser-local display misrepresents the time experienced at a remote spot.
