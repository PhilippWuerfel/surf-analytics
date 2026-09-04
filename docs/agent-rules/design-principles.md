# Design Principles

Use these as defaults, not substitutes for understanding the local system.

## Boundaries

- Keep transport, domain, persistence, and external-provider concerns distinct.
- Keep entrypoints thin: validate input, establish identity and authority, then
  delegate to domain logic.
- Make dependencies and data flow explicit. Prefer designs that are easy to
  navigate over designs that hide behavior behind indirection.
- Isolate external services behind narrow interfaces when doing so protects a
  real boundary or improves testability.

## Composition

- Prefer small components with clear responsibilities over mode-heavy units that
  coordinate unrelated concerns.
- Keep abstractions near their first use. Promote them only when reuse or a
  stable domain boundary justifies the extra concept.
- Favor reversible decisions when requirements are still uncertain.
- Use established project patterns unless changing the pattern is part of the
  task.

## Operability

- Design important behavior so developers and agents can observe and verify it.
- Keep core development paths usable without unnecessary production dependencies
  when practical.
- Test substitutes must not silently turn a real failure into apparent success.

## Application Architecture

- Preserve the server-rendered Django monolith unless an accepted decision
  changes that architecture.
- Keep entrypoints thin and delegate application behavior to capability-oriented
  services.
