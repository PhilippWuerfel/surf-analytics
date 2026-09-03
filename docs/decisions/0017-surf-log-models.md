# ADR 017: SurfLogBase abstract model + SurfSpotCheck

[Decision index](README.md)

**Date**: 2026-03-12
**Status**: Active

**Decision**: Introduce `SurfLogBase` abstract model as shared base for `SurfSession` and new `SurfSpotCheck` model. Each child keeps its own `surfspot` and `user` FK fields (preserving existing `related_name` values). `SurfSpotCheck` captures quick spot observations without a surf session.

**Rationale**: Surfers frequently check spots without surfing. Capturing these observations provides "negative data" (bad conditions observed) valuable for future ML recommendations and enriches spot insights. The abstract base avoids field duplication across models while producing zero SQL changes to the existing `surf_surfsession` table — only a new `surf_surfspotcheck` table is created.

**Alternatives considered**:
- Single model with `is_check` boolean: Simpler but pollutes session data with non-sessions, makes queries awkward, and prevents model-specific fields
- Concrete base table (multi-table inheritance): Adds JOIN overhead on every query and complicates the migration
- No shared base: Would duplicate 6+ field definitions and drift over time

**Trade-off**: Abstract inheritance means no shared DB table for cross-type queries. Mitigated by combining querysets in Python (e.g., home page recent activity merges sessions + checks, sorted by datetime).

