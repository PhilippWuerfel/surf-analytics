# ADR 028: Exclude tide from auto-derive preferences

[Decision index](README.md)

**Date**: 2026-03-23
**Status**: Active

**Decision**: Remove tide phase and sea level height from `derive_spot_preferences()`. Users set `best_tide` manually. Tide scoring and Insights visualizations remain unchanged.

**Rationale**: The P25-P75 percentile approach used for swell/wind derivation is statistically invalid for tide. Tide phase at session time is near-uniformly distributed — surfers go when their schedule allows, not based on tide. Analysis (NB25) confirmed: KS tests cannot reject uniformity for any spot with sufficient data, P25-P75 always converges to "mid", and small samples produce noise. Unlike swell direction (which varies day-to-day and users self-select for), the ~12.5h tide cycle means session timing relative to tide is essentially random. Additionally, 90%+ of sessions are unrated, so there is no signal to discriminate good vs bad tide conditions.

**Alternatives considered**:
- KS uniformity gate before deriving: Only derive when p < 0.05. Theoretically sound but requires rated data that doesn't exist yet
- Spot-level `best_tide` as fallback: Use `SurfSpot.best_tide` as default for user preferences. Viable future enhancement but orthogonal to the derivation problem
