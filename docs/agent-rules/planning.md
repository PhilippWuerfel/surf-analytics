# Planning Convention

Use the smallest process appropriate for the change.

## Small

For a bug fix, field addition, or template tweak: inspect, implement, and run focused tests. A plan file is unnecessary.

## Medium

For a new view, task, or refactor:

1. Read `docs/SPEC.md`, `docs/architecture.md`, and only the relevant ADRs
   from `docs/decisions/` when behavior or conventions are involved.
2. Explore the current implementation.
3. Write a short plan and get approval when scope or tradeoffs are non-obvious.
4. Implement and verify.

## Large

For a new feature, app, or architecture change:

1. Read `docs/SPEC.md`, `docs/architecture.md`, and the relevant ADRs from
   `docs/decisions/`.
2. Write `docs/plans/YYYY_MM_DD-<topic>.md`, or a directory with an overview for a multi-PR initiative.
3. Define goal, scope, exclusions, decisions, acceptance criteria, and verification.
4. Get explicit approval before application-code implementation.
5. Implement with tests and update source-of-truth docs in the same change.

An approved active plan governs the work. If implementation evidence or changed
requirements require a departure, investigate the conflict and discuss it with
the developer first.

Keep active plans limited to current work. Archive completed or abandoned plans
under `docs/archive/`.
