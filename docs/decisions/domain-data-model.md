# Domain Data Model

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

Surf locations can be shared, while preferences, notes, favorites, statistics,
sessions, and observations belong to individual users. A spot observation is
not necessarily a surf session.

## Decision

Keep public and private location metadata in `SurfSpot`, with ownership and
visibility enforced by the server. Store user-specific spot data in
`UserSurfSpotPreferences` and `SurfSpotSessionStats`.

Model `SurfSession` and `SurfSpotCheck` as separate records sharing the abstract
`SurfLogBase` fields. Combine them at service or presentation boundaries when a
unified activity stream is needed.

## Consequences

- Public locations avoid duplicate spot and forecast data while personal data
  remains scoped by user.
- Session-only and check-only fields remain clear.
- Cross-log queries require explicit composition because the abstract base has
  no database table.

## Alternatives

- Per-user duplicate spots waste provider and storage work.
- Shared preferences cannot represent different surfers.
- One log table with a type flag would make session semantics and validation
  less explicit.
