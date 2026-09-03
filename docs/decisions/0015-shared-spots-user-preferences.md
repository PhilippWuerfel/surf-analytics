# ADR 015: Public/shared surf spots with per-user preferences

[Decision index](README.md)

**Date**: 2026-03-11
**Status**: Active

**Decision**: Add `visibility` field to `SurfSpot` (private/public). Extract all condition preference fields (`best_*`) from `SurfSpot` into a new `UserSurfSpotPreferences` model (per-user, per-spot). Make `SurfSpotSessionStats` per-user. Manage preferences exclusively via the Insights tab on spot detail (HTMX inline editing), not on spot create/edit forms.

**Rationale**: Multiple users creating the same spot (e.g., Zurriola) led to redundant weather API calls and no starter set for new users. Public spots solve this. Preferences must be per-user since different surfers have different optimal conditions at the same spot. Moving preference editing to the Insights tab (where the AnglePicker map and session data live) provides better context than the create/edit forms.

**Alternatives considered**:
- Keep preferences on SurfSpot with shared spots: Different users need different preferences at the same spot — doesn't work
- AnglePicker on create/edit forms: Removed — too much UI complexity on forms focused on spot metadata. Insights tab provides better context (map + session data alongside preferences)
- Bidirectional sync (input fields ↔ AnglePicker): Deferred — one-way (map → inputs) is simpler and sufficient

