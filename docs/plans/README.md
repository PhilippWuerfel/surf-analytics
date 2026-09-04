# Plans

Plans coordinate concrete work that must survive beyond one session. They are
not a second roadmap, architecture document, or issue history.

## Current Plans

| Plan | Status |
|---|---|
| [Hardening](2026-06-13-hardening.md) | Active; Phase 3 is next |
| [Workflow-adoption findings](2026-09-03-workflow-adoption-findings.md) | Proposed for discussion |

## Lifecycle

- Use the current session or an issue for focused work.
- Create a plan for long-running, interruptible, risky, or coordinated work.
- Name it `YYYY-MM-DD-topic.md`, start from [`plan.md`](plan.md), and add it to
  the table above.
- Keep goals, scope, decisions, progress, and verification current as work
  proceeds.
- An accepted active plan governs its implementation. Investigate and discuss a
  material departure before proceeding.
- On completion, move durable behavior to the specification or architecture and
  durable rationale to a decision record. Then delete the plan; use Git for
  history unless a concrete operational reason requires an archive.
