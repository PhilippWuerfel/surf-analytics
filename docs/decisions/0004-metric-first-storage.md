# ADR 004: Metric-first data storage

[Decision index](README.md)

**Date**: Project inception
**Status**: Active (updated 2026-03-27)

**Decision**: Store all data in metric units. Convert units only at the display layer through the centralized `surfhub/units.py` helpers defined by ADR-011.

**Rationale**: APIs return metric data. Storing in one system avoids conversion errors and simplifies queries. Imperial is a display concern, not a data concern.

