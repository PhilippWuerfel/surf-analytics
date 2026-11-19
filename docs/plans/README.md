# Plans

Repository plans coordinate concrete work that is long-running, interruptible,
or needs coordination beyond the current task. Use the current session or an
issue for focused work. The complete boundary between document types is defined
in the [knowledge ownership section](../../AGENTS.md#knowledge-ownership).

## Active Plans

| Plan | Date | Status |
|---|---|---|
| [Tide phase interpolation fix](2026-11-11-tide-phase-interpolation.md) | 2026-11-11 | Implemented; production correction pending |
| [HTMX 1.9.12 to 2.0.11](2026-10-02-htmx-2-upgrade.md) | 2026-10-02 | Proposed; awaiting owner approval |
| [Workflow-adoption product decision](2026-09-03-workflow-adoption-findings.md) | 2026-09-03 | Deferred; manual-session merge intent after spot uniqueness lands |

## Lifecycle

- Name a plan `YYYY-MM-DD-topic.md`, include its date and current status, and add
  it to the active index.
- [`_template.md`](_template.md) is an authoring template, not an active plan.
  Copy it to the dated topic name, add that file rather than the template to the
  index, and keep it current while implementation proceeds.
- Move durable behavior and system facts to specifications or architecture and
  durable rationale to a decision when the work finishes.
- Delete the completed plan by default and use Git for ordinary history.
- Archive a completed plan only when its execution history has concrete
  operational value for a migration, incident, or rollout.

Archived plans use `Completed` status and are not active guidance.
