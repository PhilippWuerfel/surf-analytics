---
name: retro
description: Look back at recent pull requests with the owner, learn from the evidence, and propose at most one change to the way of working. Use when the owner asks for a retro or what to learn from recent work; do not use for planning the next change or reviewing a diff.
compatibility: Requires git and an authenticated GitHub CLI.
---

# Retro

1. **Scope.** Use the period the owner names. Otherwise propose one, starting
   at this project's last retro if a pull request titled `Retro: ...` shows it,
   here or in the template repository named in `.copier-answers.yml`.
2. **Collect evidence** from that period: all pull requests, also open and
   closed unmerged ones, commits, issues, and CI runs, also on the default
   branch:
   - what merged quickly, and what stalled, was replaced, or was thrown away;
   - commits after the pull request opened, and follow-up pull requests: what
     was missed, and could it have been known earlier?
   - what should not have happened: bugs found after a merge, reverts, security
     problems, failed or unstable checks. For each, find the change that caused
     it and the check that should have caught it. Green CI alone proves
     little; failures seen only locally count too;
   - entries under Unexpected Failures and open points under Not Verified,
     especially ones that repeat;
   - how much work went into the product and how much into the process;
   - whether the change from the last retro helped.
3. **Show the owner** at most five observations, what worked included, each
   with its pull request. Separate facts from your interpretation. Then ask
   what the evidence cannot show: what they had to repeat, what annoyed them,
   and what was unnecessary. Wait for the answer.
4. **Propose at most one change** for the most costly cause that is likely to
   recur. Removing or shortening a rule counts, and so does changing nothing.
   Prefer a test, hook, or CI check over a rule. Put a rule that helps every
   project in the shared template, otherwise in this project. A one-off
   mistake without material risk needs no rule. A defect that is still open
   becomes an issue with the owner's agreement; it does not count as the one
   change.
5. **After the owner agrees,** make the change in a pull request titled
   `Retro: <change>`, with the observation behind it and how the next retro
   can tell whether it helped.
