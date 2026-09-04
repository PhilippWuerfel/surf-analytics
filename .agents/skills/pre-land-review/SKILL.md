---
name: pre-land-review
description: Review a branch, commit range, pull-request diff, or uncommitted changes before merge. Use for explicit code-review and ready-to-land requests; do not use for implementation or generic test requests.
compatibility: Requires git and repository read access.
metadata:
  audience: developers
  workflow: read-only-review
---

# Pre-Land Review

Perform a read-only, low-noise review. Findings are the primary output. Do not
edit files unless the user subsequently asks for fixes.

## Resolve Scope

Honor the user's requested base, range, PR, or file scope first. Otherwise:

1. Inspect the current branch and configured upstream.
2. Prefer a local default branch (`main`, then `master`) as the comparison base.
3. Find the merge base and inspect `BASE...HEAD`.
4. Inspect staged, unstaged, and relevant untracked files separately.
5. State the exact refs and scopes reviewed.

Do not fetch automatically. Fetch changes refs and uses the network; ask first
when fresh remote state is necessary. If no suitable base exists, choose a
reasonable local fallback and disclose it.

Useful commands:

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

## Load Applicable Guidance

Read root and applicable nested `AGENTS.md` files, then load the always-on rules.
Use task routing and changed paths to select additional rules, architecture,
decisions, or plans. Do not load the whole documentation tree by default.

## Review Priorities

Report concrete, evidenced issues in this order:

1. correctness and behavioral regressions;
2. security, authorization, privacy, and secret exposure;
3. data integrity and destructive behavior;
4. violations of applicable rules, architecture, or accepted decisions;
5. missing tests for changed behavior;
6. harmful scope creep or duplication.

Do not report formatter preferences, speculative abstractions, obvious missing
comments, or performance concerns without evidence.

## Verify Findings

- Trace the real execution path before asserting a bug.
- Use file and line references.
- Reproduce high-impact findings with a focused read-only command when practical.
- Distinguish confirmed defects from questions or residual risk.
- Do not run browser smoke tests unless separately requested.

Classify findings by impact:

- **Blocker:** likely security incident, data loss, broken release, or core
  behavior failure; must be fixed before landing.
- **Major:** real bug or regression with meaningful user or operator impact.
- **Minor / Question:** bounded defect, ambiguity, or maintainability risk worth
  resolving.

## Report

```markdown
## Blockers

- `path:line` — Problem, impact, and the smallest safe direction.

## Majors

- `path:line` — Problem, impact, and the smallest safe direction.

## Minors / Questions

- `path:line` — Problem or question and why it matters.

## Summary

What the change does, overall landing risk, and checks not performed.
```

Omit empty severity sections. If there are no findings, state that explicitly
and identify any tests or runtime checks that were not performed.
