# Documentation Governance

## Canonical Sources

- `AGENTS.md` is the self-contained repository entrypoint and task router.
- `CLAUDE.md` contains only the `@AGENTS.md` compatibility import.
- `docs/agent-rules/` contains recurring implementation constraints.
- `.agents/skills/` contains repeatable workflows.
- Do not mirror canonical guidance into provider-specific directories.

## Ownership

- `docs/SPEC.md`: user-visible behavior, models, and business rules.
- `docs/architecture.md`: current system shape and cross-cutting invariants.
- `docs/decisions/`: rationale and alternatives for consequential decisions.
- `docs/ROADMAP.md`: future priorities.
- `docs/plans/`: current approved implementation work.
- `docs/archive/`: completed or abandoned plans and historical audits.

Keep current behavior in the specification, current structure in architecture,
implementation constraints in agent rules, and multi-step procedures in skills.
Reference canonical content instead of copying it.

## Lifecycle

- Keep active plans small and current; archive them when work stops or completes.
- Add an ADR only for a consequential decision whose rationale will matter later.
- Test client discovery only when discovery structure changes or a supported
  client is upgraded.
- Use the `documentation-review` skill after documentation or agent-guidance
  changes.
