---
name: implement-change
description: Implement one change from a plan and open its pull request with evidence for each acceptance criterion. Use when the owner asks to implement a planned change; do not use for work outside a plan.
compatibility: Requires git and an authenticated GitHub CLI.
---

# Implement Change

The plan rules, including when to stop and ask, are in `docs/plans/README.md`;
approval boundaries are under Ask First in `AGENTS.md`.

1. Read the plan, the change, and the documents they link. Confirm readiness
   under the plan lifecycle. If the owner has not confirmed the acceptance
   criteria and docs impact, show them and wait for confirmation. If there
   are blocking questions, outstanding approvals, or a dependency that is
   neither merged nor in an open pull request, stop and tell the owner what
   is missing.
2. Create the branch as `AGENTS.md` describes, with the change ID in its name.
3. Run relevant baseline checks and record existing failures. For bugs and
   critical behavior, prefer a failing behavioral test before implementation
   when practical.
4. Implement against the confirmed acceptance criteria and verify each with
   its planned check, using evidence appropriate to the behavior. Stop and
   ask when the plan rules or Ask First require it.
5. Apply the confirmed docs impact and nothing more. Include the plan changes
   as its lifecycle describes and pass the confirmed acceptance criteria
   unchanged to the review and the PR evidence.
6. Run relevant and project-required local checks; leave broader checks to
   CI where configured. Have the diff reviewed as `AGENTS.md` describes. Fix
   what the review finds, or stop as the plan rules require; keep each finding
   you leave unfixed, with the reason, for the pull request.
7. Open the pull request against the branch you created it from, titled
   `<change ID>: <title>`, and fill in `.github/pull_request_template.md`.
   Then check the CI result: fix failures the change caused, record failed
   checks under Unexpected Failures, and list checks that have not finished
   under Not Verified.
