---
name: pre-land-review
description: Review a branch, commit range, pull-request diff, or uncommitted changes before merge. Use for explicit code-review and ready-to-land requests; do not use for implementation or generic test requests.
compatibility: Requires git and repository read access.
metadata:
  audience: developers
  workflow: read-only-review
---

# Pre-Land Review

Perform a read-only review focused on bugs and landing risk. Do not edit files
unless the user subsequently asks for fixes.

## 1. Resolve Scope

Honor the user's requested base, range, PR, or file scope first. Otherwise:

1. Inspect the current branch and configured upstream.
2. Prefer local `main` as the default base when it exists.
3. Find the merge base and inspect `BASE...HEAD`.
4. Inspect staged, unstaged, and relevant untracked files separately.
5. State the exact refs and scopes reviewed.

Do not fetch automatically. Fetch changes refs and uses the network; ask first
when fresh remote state is necessary. If no suitable base exists, choose a
reasonable local fallback and disclose it.

Useful read-only Git commands include:

```bash
git status --short --branch
git branch --show-current
git rev-parse --abbrev-ref --symbolic-full-name @{upstream}
git merge-base main HEAD
git diff --stat main...HEAD
git diff main...HEAD
git diff --cached
git diff
git ls-files --others --exclude-standard
```

Inspect relevant untracked files directly. Exclude generated caches and local
artifacts unless they are intentionally part of the proposed change.

## 2. Load Relevant Rules

Always read `AGENTS.md`. Then load only guidance matching changed paths:

- Python, models, services, tasks, or settings: `docs/agent-rules/backend.md`
- Templates, theme, or frontend source: `docs/agent-rules/frontend.md`
- Docs, rules, skills, or agent adapters: `docs/agent-rules/documentation-governance.md`
- Medium/large behavior changes: `docs/agent-rules/planning.md`,
  `docs/SPEC.md`, `docs/architecture.md`, and only the relevant ADRs from
  `docs/decisions/`

## 3. Review Priorities

Report concrete, evidenced issues in this order:

1. Correctness and behavioral regressions.
2. Security and authorization.
3. Data integrity and destructive behavior.
4. Violations of loaded repository rules.
5. Missing tests for changed behavior.
6. Scope creep or harmful duplication.

Do not report formatter preferences, speculative abstractions, obvious missing
comments, or performance concerns without evidence.

## 4. Verify Findings

- Trace the real execution path before asserting a bug.
- Use file and line references.
- Reproduce high-impact findings with a focused read-only command when practical.
- Distinguish confirmed defects from questions or residual risk.
- Do not run browser smoke tests unless separately requested.

## Report

```markdown
## Summary

What the change does and the overall landing risk.

## Blockers

- `path:line` - Problem and impact.

## Majors

- `path:line` - Problem and impact.

## Minors / Questions

- `path:line` - Problem, gap, or question.
```

Omit empty severity sections. If there are no findings, state that explicitly
and identify any tests or runtime checks that were not performed.
