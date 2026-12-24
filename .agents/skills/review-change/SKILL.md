---
name: review-change
description: Review the diff of one pull request in a fresh context against its acceptance criteria and the project rules, and report findings without fixing them. Use before opening a pull request or when the owner asks for a review; for documentation-only changes use documentation-review.
compatibility: Requires git and repository read access.
---

# Review Change

Run in a fresh context without the conversation that wrote the change, such
as a subagent or a new session. Read only: report findings, do not fix them.

1. Read the full diff against its base branch, `AGENTS.md`, and the acceptance
   criteria the owner confirmed before implementation. Use the criteria
   supplied for review or recorded in the pull request, and report any
   difference from the base plan or linked issue. Outside a plan, also
   check the criteria against the owner's request, which the caller supplies
   verbatim.
2. For each acceptance criterion, check that the diff meets it and that its
   evidence could detect missing or incorrect behavior, rather than merely
   mirror the implementation. An automated test for new or fixed behavior
   must fail without the change.
3. Report correctness bugs in the changed code, behavior the change does not
   ask for, and a check that was weakened, skipped, or deleted.
4. Report a diff that is too large or does more than one thing, as
   `docs/plans/README.md` describes.
5. Report documentation changes that differ from the confirmed docs impact, and
   anything Ask First in `AGENTS.md` required approval for.

## Result

List each finding with file and line, what is wrong, and why it matters, or
write "no findings". State what could not be verified.
