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

## Resolve scope

Honor a user-specified base, range, PR, commit, or file scope. Otherwise:

1. Inspect the branch, configured upstream, and working-tree status.
2. Prefer a local default branch (`main`, then `master`) as the comparison base.
3. Find the merge base and inspect `BASE...HEAD`.
4. Inspect staged, unstaged, and relevant untracked files separately.
5. State the exact refs and scopes reviewed.

Do not fetch automatically. Fetching changes repository refs and requires
network access; ask only when fresh remote state is necessary. If no suitable
base exists, choose a reasonable local fallback and disclose it.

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

Inspect relevant untracked files directly. Exclude caches and local artifacts
unless they are intentionally part of the proposed change.

## Load applicable guidance

Read root and applicable nested `AGENTS.md` files, then load the repository's
always-on `golden-rules.md` and `agent-behavior.md`. Use task routing and changed
paths to select any additional rules, architecture, decisions, or plans. Do not
load the entire documentation tree by default. When a change affects product or
domain behavior, read the relevant specifications when the repository uses
them. When a change affects architecture or established boundaries, read the
decision index and relevant records.

## Review priorities

Report concrete, evidenced issues in this order:

1. correctness and behavioral regressions;
2. security, authorization, privacy, and secret exposure;
3. data integrity and destructive behavior;
4. violations of applicable repository rules or architecture;
5. missing tests for changed behavior;
6. harmful scope creep or duplication.

Trace the actual execution path before asserting a bug. Cite file and line.
Use a focused safe command when it can confirm a high-impact finding. Do not
report formatter preferences, speculative abstractions, obvious missing
comments, or performance concerns without evidence.

Classify findings by impact:

- **Blocker:** likely security incident, data loss, broken release, or core
  behavior failure; must be fixed before landing.
- **Major:** real bug or regression with meaningful user or operator impact.
- **Minor / Question:** bounded defect, ambiguity, or maintainability risk worth
  resolving; avoid speculative entries.

Distinguish confirmed findings from questions and residual risk. If evidence is
insufficient, ask or omit the claim.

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

Omit empty severity sections. If there are no findings, say so explicitly and
name any tests or runtime checks not performed.
