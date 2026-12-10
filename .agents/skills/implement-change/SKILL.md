---
name: implement-change
description: Implement one change from a merged plan in docs/plans/ and open its pull request with evidence for each acceptance criterion. Use when the owner asks to implement a planned change; do not use for work outside a plan.
compatibility: Requires git and an authenticated GitHub CLI.
---

# Implement Change

The plan rules, including when to stop and ask, are in `docs/plans/README.md`;
approval boundaries are under Ask First in `AGENTS.md`.

1. Read the plan, the change, and the documents they link. If the change has
   open questions, or depends on a change that is neither merged nor in an
   open pull request, stop and tell the owner what is missing.
2. Create the branch as `AGENTS.md` describes, with the change ID in its name.
3. Run the project's checks before changing anything, and note any that
   already fail.
4. For each acceptance criterion, write its check, usually a test, and
   confirm that it fails for the expected reason. Then implement until it
   passes. Stop and ask when the plan rules or Ask First require it.
5. Apply the agreed docs impact and nothing more, and update the plan as its
   rules describe.
6. Run all checks. Have the diff reviewed with `review-change`, and with
   `documentation-review` if it changes documentation. Fix what they find,
   or stop as the plan rules require; keep each finding you leave unfixed,
   with the reason, for the pull request.
7. Open the pull request against the branch you created it from, titled
   `<change ID>: <title>`, and fill in `.github/pull_request_template.md`.
