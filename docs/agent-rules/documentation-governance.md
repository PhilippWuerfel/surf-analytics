# Documentation Governance

## Canonical Sources

- `AGENTS.md` is the self-contained repository entrypoint.
- `docs/agent-rules/` contains task-specific implementation guardrails.
- `.agents/skills/` contains canonical repeatable workflows.
- `CLAUDE.md` and `.claude/` contain Claude Code compatibility imports only.
- Do not create `.opencode/`, `.codex/`, or `.pi/` configuration unless a concrete unsupported capability requires it.

OpenCode and Codex discover `AGENTS.md` and `.agents/skills/` directly. Pi
discovers the same files after project trust is granted.
Claude Code uses `CLAUDE.md`, path-scoped `.claude/rules/`, and symlinked
`.claude/skills/`. Generic ChatGPT conversations require repository context to
be supplied through their active project or coding surface.

## Where Information Belongs

- `docs/SPEC.md`: user-visible behavior, models, relationships, business rules, and data lifecycle.
- `docs/DECISIONS.md`: non-obvious architecture, UX, package, security, and domain decisions.
- Agent rule: recurring implementation constraints.
- Skill: an on-demand, repeatable multi-step workflow.
- Plan: temporary implementation scope, sequencing, and acceptance criteria.
- PR description or archive: migration history and one-time audits.

## Synchronization Checklist

When behavior, contracts, architecture, or agent setup changes, review as applicable:

- `AGENTS.md`
- `README.md`
- `docs/SPEC.md`
- `docs/DECISIONS.md`
- `docs/ROADMAP.md`
- `docs/plans/` and `docs/archive/`
- `docs/agent-rules/`
- `.agents/skills/`
- `CLAUDE.md` and `.claude/` adapters

## Guardrails

- Keep `AGENTS.md` concise and operational.
- Load task-specific details on demand.
- Do not repeat complete workflows in docs, commands, and skills.
- Keep provider-specific adapters thin and mechanically linked to canonical content.
- Remove or archive stale migration reports instead of maintaining them as current guidance.
- Keep generated artifacts and personal settings out of version control without hiding shared project behavior.
