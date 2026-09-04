# Documentation

## Ownership

| Knowledge | Canonical source |
|---|---|
| Onboarding and setup | `README.md` |
| Agent entrypoint and routing | `AGENTS.md` |
| Current product behavior and domain rules | `docs/SPEC.md` |
| Current system shape and code map | `docs/architecture.md` |
| Consequential choices and rationale | `docs/decisions/` |
| Current product direction | `docs/ROADMAP.md` |
| Long-running approved or proposed work | `docs/plans/` |
| Recurring engineering guidance | `docs/agent-rules/` |
| Repeatable procedures | `.agents/skills/` |

## Discipline

- Keep each concept in one canonical location and link to it elsewhere.
- Update behavior and its governing documentation in the same change.
- Keep current facts separate from rationale, future intent, and temporary
  plans. Use Git as the default history.
- Prefer repository-relative links and English shared documentation.
- Remove stale guidance instead of preserving it for hypothetical compatibility.
- Add a rule only for a recurring need or material risk, a decision only for a
  consequential choice, and a plan only for work that must persist.
- Add nested instructions only for a subtree with genuinely different commands
  or constraints.

Do not document details that are clearer and more reliably current in code,
tests, generated references, or Git history. After documentation changes, use
the [`documentation-review`](../../.agents/skills/documentation-review/SKILL.md)
skill.
