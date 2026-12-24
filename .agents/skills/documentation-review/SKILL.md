---
name: documentation-review
description: Review changed project documentation, plans, decisions, rules, and skills for accuracy, ownership, and stale content. Use after documentation or agent-guidance changes; do not use for ordinary application-only changes.
compatibility: Requires git and repository read access.
---

# Documentation Review

Review only the documentation affected by the current change and its canonical
sources. Read the knowledge-ownership section of `AGENTS.md` first.

## Review

1. Inspect the requested diff and separate committed, staged, unstaged, and
   relevant untracked files.
2. For a documentation-only change, check that the diff meets the supplied
   acceptance criteria. Outside a plan, also check the criteria against the
   owner's request, which the caller supplies verbatim.
3. Verify behavioral claims against the implementation, tests, and relevant
   specifications.
4. Verify architecture claims against `docs/architecture.md` and relevant
   accepted decisions.
5. Keep plans limited to upcoming work and its outcome; delete completed or
   abandoned plans after durable knowledge moves to its canonical source.
6. Check changed local links and referenced paths directly.
7. Check that rules and skills do not duplicate canonical content or create
   provider-specific copies.
8. Run `git diff --check`.

## Result

Report concrete inconsistencies with file and line references. State the exact
scope reviewed and anything that could not be verified.
