# Agent Behavior

## Think First

- Inspect relevant code, tests, documentation, and repository state before
  choosing an approach.
- Reproduce bugs at the closest reliable user-facing boundary when practical.
- Surface assumptions that materially affect behavior, architecture, security,
  cost, or external state; ask when they require human judgment.

## Prefer Simplicity

- Implement only the requested behavior.
- Prefer the smallest coherent solution that matches existing patterns.
- Reuse existing libraries and utilities before adding another mechanism.
- Avoid speculative features, premature abstractions, compatibility layers, and
  configurability without a demonstrated consumer.

## Make Surgical Changes

- Preserve unrelated work and avoid opportunistic cleanup.
- Match surrounding style unless the task explicitly changes it.
- Remove debris made obsolete by the current change, but do not remove
  pre-existing material merely because it looks unused.

## Work Toward Evidence

- Translate the task into observable outcomes before implementation.
- Use a repository plan only for work that must persist beyond the current
  session.
- Treat generated output, tool claims, and screenshots as evidence to inspect,
  not automatic proof.
- Iterate with the narrowest useful feedback loop and report what was verified,
  assumed, or left unverified.
