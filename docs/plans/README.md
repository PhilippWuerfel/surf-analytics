# Plans

Repository plans coordinate concrete work that is long-running, interruptible,
or needs coordination beyond the current task. Use the current session or an
issue for focused work. The complete boundary between document types is defined
in the [documentation ownership table](../agent-rules/documentation.md#ownership).

## Active Plans

| Plan | Date | Status |
|---|---|---|
| [Basecoat and Django Cotton integration](2026-10-03-basecoat-cotton-integration.md) | 2026-10-03 | Active; foundation and spots reviewed; session/check fast checks passed; remaining page workers assigned; dedicated final browser acceptance pending |
| [Known typing and UI issues](2026-10-02-known-issues-follow-up.md) | 2026-10-02 | Proposed; eight retained observations, implementation separate from dependency refresh |
| [HTMX 1.9.12 to 2.0.11](2026-10-02-htmx-2-upgrade.md) | 2026-10-02 | Proposed; awaiting owner approval |
| [PR 35 button context closeout](2026-09-05-pr35-button-context-closeout.md) | 2026-09-05 | Published PR updated; review against current main and merge/closeout pending |
| [PR 36 chart midnight closeout](2026-09-05-pr36-chart-midnight-closeout.md) | 2026-09-05 | Local candidate exists; integration pending after PR 35 |
| [Hardening](2026-06-13-hardening.md) | 2026-06-13 | Active; Phase 3 is next |
| [Workflow-adoption findings](2026-09-03-workflow-adoption-findings.md) | 2026-09-03 | Proposed remaining decisions; merged findings resolved |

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
