# AI Collaboration Audit & Refactor Prompt

Use this prompt when starting an AI collaboration cleanup on any project.
Paste it into a new Claude Code conversation in plan mode.

---

Audit and refactor my AI collaboration setup (CLAUDE.md, rules, memory, documentation) to follow official Claude Code best practices and prevent drift.

## Reference material
- Official docs: https://code.claude.com/docs/en/memory
- Example project (if available): [path or repo]

## Audit checklist

### 1. CLAUDE.md size and scope
- Target: <200 lines (official recommendation)
- Should contain ONLY: Things that prevent me from going wrong (e.g. guard rails).
- Should NOT contain: reference material derivable from code, other rules or documentation files
- Test each section: "Is this a guard rail (prevents wrong direction) or reference material (I can look it up)?" Remove reference material.

### 2. .claude/rules/ (path-scoped)
- Move domain-specific rules to path-scoped files (backend, frontend, etc.)
- Each rule should be a guard rail, not a reference manual
- Test: "Is the rule the source of truth, or is the code?" If code is source of truth, don't duplicate.
- Keep rules that prevent real mistakes (architecture patterns, import restrictions, non-obvious conventions)
- Remove rules that duplicate defaults, tooling configs, or standard framework knowledge

### 3. .claude/commands/ and skills
- Add /brainstorm if missing (exploration mode, no code)
- Check for other useful slash commands
- Audit installed skills (`.claude/skills/`) -- check if they reference your actual stack and tools, or are generic templates with placeholder scripts. Remove skills that add no project-specific value
- When creating commands, reference source files (rules, CLAUDE.md) instead of copying their content -- commands are subject to DRY too

### 4. .gitignore
- Must NOT ignore .claude/ entirely
- Should selectively ignore: .claude/skills/, .claude/agents/, .claude/worktrees/, .claude/settings.json, .claude/settings.local.json
- Should track: .claude/rules/, .claude/commands/
- Before deleting files in gitignored directories, check setup scripts (e.g., `tools/setup-ai.sh`) -- they may intentionally create files there

### 5. Auto memory cleanup
- Check MEMORY.md for stale references to non-existent files
- Remove topic files that duplicate CLAUDE.md, SPEC, or code-derivable info
- Memory = things NOT in the codebase that rarely change (user preferences, feedback corrections, external references)
- Delete anything that drifts: architecture snapshots, project status, file paths, test counts -- these go stale silently and mislead

### 6. Documentation cross-reference
- Check all file path references in docs (wrong paths mislead directly)
- Check for superseded decisions still marked "Active"
- Check for features listed as "TODO" that are already built
- Check for reference material that will drift (token values, component APIs, task schedules) -- point to source files instead
- Update "Last updated" dates

### 7. Redundancy elimination
- No information should exist in more than one place
- CLAUDE.md vs rules: rules hold domain-specific details, CLAUDE.md holds project-wide guard rails
- CLAUDE.md vs SPEC: SPEC holds system behavior, CLAUDE.md holds development rules
- CLAUDE.md vs ROADMAP: ROADMAP holds status/priorities, CLAUDE.md references it
- Rules vs code: if code is the source of truth, rules should say "read the file" not duplicate content
- Commands and docs are subject to DRY too -- when creating commands, reference source files (rules, CLAUDE.md) instead of copying their content

### 8. Makefile (optional but recommended)
- Single entry point for common commands (check, test, format, up, down, smoke)
- Simplifies CLAUDE.md commands section
- Aligns CI with local dev workflow

## Structural alignment -- every project should have these

### 9. CLAUDE.md section structure
Use these canonical sections (merge anything that doesn't fit):

```
Project          -- 1-2 lines, what this is
Project Phase    -- early-stage / mature / legacy (sets risk tolerance)
Goals & Vision   -- what NOT to build is as important as what to build
Project Structure -- 5-line summary, not a file tree
Commands         -- Makefile targets or equivalent
Validation       -- what must pass before work is complete (e.g., `make check`, `make smoke`)
Rules            -- all guard rails in one section, sub-headers for Communication / Engineering / Git
Documentation    -- table of doc files and when to read them
```

Anti-patterns to fix:
- "Engineering Rules" vs "AI Collaboration" vs "Code Style" -- these are all rules for the same audience (the AI). Merge into one "Rules" section.
- "Current Status & Roadmap" in CLAUDE.md -- belongs in ROADMAP.md, will drift immediately
- "Architecture" in CLAUDE.md -- belongs in SPEC.md or is derivable from code
- "Stack" in CLAUDE.md -- usually reference material. Keep in README.md; put tech restrictions (e.g., "no React") in path-scoped rules instead

### 10. Validation section
Every project needs an explicit "what must pass" section. Without it, Claude skips verification or invents its own.

```
### Validation
Feature work must pass before completion:
- `make check` -- lint, format, tests
- `make smoke` -- Docker build, stack up, health check
```

### 11. Rules section -- merge, don't split
One audience (Claude), one purpose (guard rails). Don't split by who the rule is "for":

Bad:
```
### Engineering Rules
### AI Collaboration
### Code Style
```

Good:
```
## Rules
### Communication -- tone, feedback style
### Engineering -- DRY, doc updates, scope limits, confirmation requirements
### Git -- commit message format
```

### 12. Rule deduplication with defaults
Remove rules that Claude Code already follows by default or that other tools enforce:
- "Read files before modifying" -- default behavior
- "Don't add docstrings to unchanged code" -- default behavior
- "Run linter after changes" -- Makefile/pre-commit handles this
- "Don't commit .env files" -- .gitignore handles this
- "Prefer editing [only service dir]" -- obvious from project structure

Keep rules that prevent NON-OBVIOUS mistakes:
- DRY enforcement (Claude tends to duplicate)
- UI removal confirmation (learned from incident)
- Doc update requirements (Claude won't do this unprompted)
- Scope limits ("don't add features beyond requested")

### 13. Documentation ownership table
Each doc has ONE purpose. If content fits two docs, pick ONE and reference from the other.

| Doc | Owns | Does NOT contain |
|-----|------|-----------------|
| CLAUDE.md | Dev rules, commands | System behavior, decisions, status |
| SPEC.md | System behavior | Why decisions were made, dev rules |
| DECISIONS.md | Why + alternatives | Implementation details (paths, ports) |
| ROADMAP.md | Priorities + status | Implementation details |
| README.md | Developer onboarding, stack, setup | Dev rules, system behavior specs |
| .claude/rules/ | Domain-specific guard rails | Reference material (read the code) |

### 14. Impact-based doc triggers
Doc update rules should trigger on impact, not size. Small model changes can break documented behavior; large refactors may not touch specs at all. Use: "when changes affect models, conventions, or documented behavior" rather than "after medium/large changes."

### 15. Planning convention
Define small/medium/large workflow so Claude uses the right process:

```
Small (bug fix, tweak): Just do it, run tests
Medium (new view, refactor): Plan mode, read SPEC + DECISIONS first
Large (new feature, architecture): Write spec in docs/plans/, get approval first
```

## Deliverables
- Refactored CLAUDE.md (<200 lines)
- Path-scoped .claude/rules/ files (guard rails only)
- Fixed .gitignore
- Clean auto memory
- Updated documentation (fix wrong paths, stale statuses, drift)
- Makefile with `check` and `smoke` targets
- Summary of what was removed, moved, or fixed

## Key principles

1. **Guard rails, not reference manuals** -- rules prevent wrong direction, they don't document the system
2. **Single source of truth** -- if code is the source, don't duplicate in docs
3. **Drift kills** -- duplicated info WILL diverge, then the wrong copy actively misleads
4. **Load on demand** -- path-scoped rules load only when relevant, saving context
5. **Selective tracking** -- .claude/rules/ committed, .claude/skills/ gitignored
