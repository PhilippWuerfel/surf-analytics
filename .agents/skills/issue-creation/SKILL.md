---
name: issue-creation
description: Turn findings into GitHub issues with reproduction steps and severity/evidence labels. Use when the owner asks to file, draft, or label issues; do not use for fixing the problems themselves.
compatibility: Requires git and an authenticated GitHub CLI.
metadata:
  audience: developers
  workflow: issue-creation
---

# Issue Creation

1. Keep one independently fixable problem per issue; one fix closes it.
2. Reproduce each problem yourself in isolation, for example in a rolled-back
   transaction or a temporary copy, never by changing real data. Drop findings
   that do not reproduce, or record why they could not be tested.
3. Draft each issue with the summary, **steps to reproduce** that another person
   can follow (commands or clicks, with the expected and actual result), the
   evidence, its limits, and a possible next step.
4. Label severity and evidence, and optionally area:
   - `severity:high`, `severity:medium`, `severity:low`: how strongly users or
     operations are affected.
   - `evidence:reproduced`: executed, with a measurement, log, or tool output.
   - `evidence:observed`: seen or reported, not reproduced.
   - `evidence:code-read`: derived from source only, never executed.
   - `area:*`: the repository's existing area labels
     (`gh label list --search area:`).
5. Present the list to the owner and create issues only after approval.
