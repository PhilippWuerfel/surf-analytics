# ADR 030: Explicit `has_tracking_import` flag for tracking data detection

[Decision index](README.md)

**Date**: 2026-04-04
**Status**: Archived; current behavior is documented in `docs/SPEC.md`

**Decision**: Use an explicit boolean `has_tracking_import` on `SurfSession` to detect whether a session has smartwatch data, instead of inferring from field values (`elapsed_time`, `distance`). The flag is set at the three import entry points: session creation from CSV, session update from CSV, and merge absorption.

**Rationale**: The session form exposes `elapsed_time` as "Session duration" — users can manually enter it. Inferring tracking status from `elapsed_time is not None` caused false positives that blocked auto-merge. The app knows exactly when tracking data is imported (only in `garmin.py`), so recording that fact explicitly is more robust than field-sniffing.

**Alternatives considered**:
- Check `distance` only (never in form): Works today but breaks if `distance` is ever added to the form
- `source` enum field (`manual`, `csv_import`, `merged`): Semantics become unclear after merge — does a merged session have source "manual" or "csv_import"? The flag answers the right question: "has this session received device data?"
