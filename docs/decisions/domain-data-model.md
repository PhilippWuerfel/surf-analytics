# Domain Data Model

**Last reviewed:** 2026-11-11
**Status:** Accepted

## Context

Surf locations can be shared, while preferences, notes, favorites, statistics,
sessions, and observations belong to individual users. A spot observation is
not necessarily a surf session.

## Decision

Keep public and private location metadata in `SurfSpot`, with ownership and
visibility enforced by the server. Store user-specific spot data in
`UserSurfSpotPreferences` and `SurfSpotSessionStats`. Spot identity is unique
per owner (owner, name, coordinates), not globally, so an invisible private spot
cannot block or reveal another user's spot.

Model `SurfSession` and `SurfSpotCheck` as separate records sharing the abstract
`SurfLogBase` fields. Combine them at service or presentation boundaries when a
unified activity stream is needed.

## Consequences

- Public locations avoid duplicate spot and forecast data while personal data
  remains scoped by user. Different users can still hold spots at the same
  location; consolidating them is a manual operation, not an enforced identity.
- Session-only and check-only fields remain clear.
- Cross-log queries require explicit composition because the abstract base has
  no database table.

## Alternatives

- Per-user duplicate spots waste provider and storage work.
- Global spot identity lets a private spot block other users and reveal its
  existence; reconsider it only if shared canonical spots become a real need.
- Shared preferences cannot represent different surfers.
- One log table with a type flag would make session semantics and validation
  less explicit.
