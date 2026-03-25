---
description: Workflow sizing (small/medium/large) and plan file template for feature work
---

# Planning Convention

Use the right workflow for the size of the change:

**Small** (bug fix, field addition, template tweak): Just do it, run tests.

**Medium** (new view, new task, refactor):
- Read `docs/SPEC.md` and `docs/DECISIONS.md` first
- Use plan mode (explore, design, get approval, implement)

**Large** (new feature, new app, architecture change):
1. Read `docs/SPEC.md` and `docs/DECISIONS.md` first
2. Write a spec in `docs/plans/YYYY_MM_DD-<topic>.md`
3. Get explicit approval before writing application code
4. Implement with tests
5. Update `docs/SPEC.md` and `docs/DECISIONS.md` if behavior or decisions changed

## Plan File Template

When exiting Plan Mode with an approved plan, save to `docs/plans/<YYYY_MM_DD-feature>.md`:

```
# <Feature>

## Goal
One sentence — what problem does this solve and for whom?

## Scope
What is explicitly included.

## Out of Scope
What is explicitly excluded — prevents scope creep.

## Data Models
New or modified models with fields and types.

## User Flow
Step-by-step from the user's perspective.

## Open Questions
Unresolved decisions.

## Acceptance Criteria
Concrete, testable definition of done.

## Verification
- `make check` passes
- Manual verification steps
```
