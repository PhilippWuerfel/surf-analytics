# Documentation

## Ownership

| Source | Question it answers |
|---|---|
| `README.md` | What is the project and how do I start it? |
| `AGENTS.md` | What must an agent know first? |
| `docs/specs/` | What product or domain behavior must remain true? |
| `docs/decisions/` | Why was it decided? |
| `docs/architecture.md` | How is the system broadly structured? |
| An issue or `docs/plans/` | What should change? |
| Code and tests | How is it implemented and verified? |
| `docs/agent-rules/` | How do we develop, test, and review changes? |
| `.agents/skills/` | Which repeatable workflows require a fixed sequence? |
| Git history and release notes | What changed over time? |

## Change Discipline

- Update behavior and the documentation that governs it in the same change.
- Keep each concept in one canonical location and link to it elsewhere.
- Keep current facts separate from rationale and temporary
  planning; use Git as the default history.
- Prefer repository-relative links and avoid machine-specific paths.
- Keep provider adapters thin and shared guidance provider-neutral.
- Remove or correct stale guidance rather than preserving it for compatibility
  without a consumer.

## When To Add Structure

- Add a rule after a recurring need or material risk becomes visible.
- Add or update a decision for a consequential, non-obvious choice whose current
  rationale will help future maintainers.
- Add a specification only for stable, implemented product or domain behavior
  that is useful to understand before changing the system.
- Add a repository plan only when work is long-running, interruptible, or needs
  coordination beyond the current task.
- Add a skill only when a repeatable workflow benefits from a fixed sequence.
- Add nested instructions only when a subtree has genuinely different commands
  or constraints.

Do not document details that are clearer and more reliably current in code,
tests, generated references, Git history, or project tooling.

## Project Documentation

- `docs/ROADMAP.md` records product direction and future work under
  consideration.
- Use English for shared project documentation.
