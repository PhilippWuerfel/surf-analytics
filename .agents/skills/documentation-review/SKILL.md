---
name: documentation-review
description: Review changed project documentation, plans, ADRs, rules, and skills for accuracy, ownership, and stale content. Use after documentation or agent-guidance changes; do not use for ordinary application-only changes.
compatibility: Requires git and repository read access.
metadata:
  audience: developers
  workflow: documentation-review
---

# Documentation Review

Review only the documentation affected by the current change and its canonical
sources. Read `AGENTS.md`, the always-on rules, and
`docs/agent-rules/documentation.md` first.

## Review

1. Inspect the requested diff and separate committed, staged, unstaged, and
   relevant untracked files.
2. Verify behavioral claims against the implementation and `docs/SPEC.md`.
3. Verify architecture claims against `docs/architecture.md` and relevant
   active ADRs.
4. Keep plans limited to current proposed or approved work; delete completed or
   abandoned plans after durable knowledge moves to its canonical source.
5. Check changed local links and referenced paths directly.
6. Check that rules and skills do not duplicate canonical content or create
   provider-specific copies.
7. Run `git diff --check`.

## Discovery

Only test client discovery when discovery structure changes or a supported
client is upgraded. Do not add compatibility files for hypothetical client
limitations.

## Result

Report concrete inconsistencies with file and line references. State the exact
scope reviewed and anything that could not be verified.
