# Spots

**Last reviewed:** 2026-11-11

## Scope

Surf-location identity, visibility, ownership, and user-specific spot data.

## Behavior

- The combination of owner, spot name, latitude, and longitude is unique. Another
  user's spot at the same name and coordinates, private or public, neither
  blocks creating or renaming a spot nor is revealed by it; an owner's own
  duplicate is rejected with a form error.
- Spots created through the application are private by default and owned by the
  creating user.
- Coordinates are selected when a spot is created and are not editable through
  the user-facing spot edit flow afterward.
- A private spot is visible and editable only to its owner. A public spot is
  visible to users and editable only by staff, including when its creator is not
  staff.
- Favorites, notes, optimal condition ranges, scoring weights, and derived
  session statistics are scoped to one user and one spot; they are not shared
  with other users of a public spot.
- Automatic condition and weight derivation can be enabled independently. While
  enabled, the server derives the corresponding values rather than trusting
  disabled browser inputs.
- Suggested condition ranges require enough positive session or spot-check
  evidence and remain a reviewable suggestion until the user saves them.
- Deleting a spot removes its dependent preferences, statistics, surf logs, and
  environmental data.

## Related Documentation

- [Domain data model decision](../decisions/domain-data-model.md)
- [Recommendation scoring decision](../decisions/recommendation-scoring.md)
