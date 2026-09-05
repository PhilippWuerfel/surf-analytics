# Recommendation Scoring

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

Recommendations need an explainable score that can work with incomplete user
history and strongly penalize a clearly unsuitable condition.

## Decision

Score forecast dimensions against per-user spot preferences and combine active
dimensions with a weighted geometric mean. Keep default weights in
`surf/services/scoring.py`; user preferences may override them.

Support manual preferences and server-controlled automatic derivation from
positive session and spot-check evidence. Tide preference remains manual because
existing session timing did not provide a reliable derivation signal.

## Consequences

- One poor condition can materially lower the result instead of being hidden by
  other dimensions.
- The score remains inspectable by dimension and degrades gracefully when data
  or preferences are missing.
- Disabled auto-derived form fields are recomputed on the server rather than
  trusted from browser state.

## Alternatives

- An arithmetic mean over-rewards mixed conditions.
- A machine-learning model is deferred until enough reliable labeled data and a
  concrete advantage justify its operational cost.
- Automatic tide derivation is deferred until evidence distinguishes good and
  bad tide outcomes.
