# ADR 031: Auto-merge decoupled from CSV update checkbox

[Decision index](README.md)

**Date**: 2026-04-04
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Session auto-merge (combining a manual session with tracking data) always happens automatically during CSV upload, regardless of the "Update existing sessions" checkbox. The checkbox only controls whether previously imported sessions are overwritten with newer CSV data.

**Rationale**: Merge is always safe — it only fills empty fields and never overwrites existing values. Gating merge behind the checkbox was a UX problem: users had to understand a technical distinction between "merge" and "update" to get expected behavior. Separating the concerns makes the upload flow intuitive.
