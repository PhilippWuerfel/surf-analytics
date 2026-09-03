# Documentation Governance

## Canonical Sources

- `AGENTS.md` is the self-contained repository entrypoint.
- `CLAUDE.md` is a one-line Claude Code compatibility import of `AGENTS.md`.
- `docs/agent-rules/` contains task-specific implementation guardrails.
- `.agents/skills/` contains canonical repeatable workflows.
- Do not create provider-specific compatibility files or directories unless a
  concrete unsupported capability requires them.

| Client | Repository guide | Skills | Notes |
|---|---|---|---|
| Codex | `AGENTS.md` | `.agents/skills/` | No project-specific config required |
| OpenCode | `AGENTS.md` | `.agents/skills/` | No project-specific config required |
| Claude Code | `CLAUDE.md` imports `AGENTS.md` | Read canonical workflows from `.agents/skills/` when routed there | Compatibility only; do not mirror skills into `.claude/skills/` |

Codex and OpenCode discover the canonical files directly. Claude Code reads the
one-line import recommended for repositories that use `AGENTS.md`. Do not mirror
skills into another discovery directory: OpenCode scans multiple compatible
locations, and duplicate skill IDs create unnecessary precedence and debugging
work. Client discovery behavior can change, so validate it when upgrading a
client rather than adding speculative provider configuration.

## Discovery Verification

After changing agent guidance or upgrading a supported client:

1. Run `make docs-check` for repository invariants.
2. Start the client at the repository root and from `services/surfhub/` to
   confirm it finds the root guide and repository skills.
3. For Codex, ask it to list its loaded instruction sources and available
   skills. Remember that Codex builds its `AGENTS.md` chain once per run.
4. For OpenCode, run `opencode debug skill` and confirm each repository skill
   appears exactly once.
5. For Claude Code, run `/context` and confirm `CLAUDE.md` appears under memory
   files and imports `AGENTS.md`.

## Where Information Belongs

- `docs/SPEC.md`: user-visible behavior, models, relationships, business rules, and data lifecycle.
- `docs/architecture.md`: current system shape and cross-cutting invariants.
- `docs/decisions/README.md`: compact ADR index and task routing.
- `docs/decisions/NNNN-topic.md`: full rationale and alternatives for one
  consequential decision, loaded only when relevant.
- Agent rule: recurring implementation constraints.
- Skill: an on-demand, repeatable multi-step workflow.
- Plan: temporary implementation scope, sequencing, and acceptance criteria.
- PR description or archive: migration history and one-time audits.

## Synchronization Checklist

When behavior, contracts, architecture, or agent setup changes, review as applicable:

- `AGENTS.md`
- `CLAUDE.md`
- `README.md`
- `docs/SPEC.md`
- `docs/architecture.md`
- `docs/decisions/`
- `docs/ROADMAP.md`
- `docs/plans/` and `docs/archive/`
- `docs/agent-rules/`
- `.agents/skills/`

## Guardrails

- Keep `AGENTS.md` concise and operational.
- Load task-specific details on demand.
- Do not repeat complete workflows in docs, commands, and skills.
- Avoid provider-specific adapters while supported clients can consume the
  canonical files directly. Keep the Claude Code adapter to the single
  `@AGENTS.md` import.
- Remove or archive stale migration reports instead of maintaining them as current guidance.
- Keep generated artifacts and personal settings out of version control without hiding shared project behavior.
- Run `make docs-check` after editing documentation, skills, or agent entrypoints.
