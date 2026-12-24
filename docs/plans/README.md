# Plans

A plan coordinates work that needs more than one pull request. Use the
current session or an issue for work that fits in one. The boundary between
document types is in the
[knowledge ownership section](../../AGENTS.md#knowledge-ownership).

## Lifecycle

- Agree on the observable outcome and constraints with the owner. Copy
  [`_template.md`](_template.md) to `YYYY-MM-DD-topic.md` in this folder.
  Keep one plan per outcome and detail only the next useful changes.
  Add further changes as implementation and review reveal what is needed.
- List later changes in their intended order, with one to three sentences each:
  the benefit, decisions already made, and open questions. Leave out
  implementation details. Give them the same `### <id>: <title>` heading under
  `## Changes` as the next one, so the status overview shows them.
- A change is the work of one pull request: self-contained, with its tests,
  useful to a user or a later change, and `main` keeps working after it merges.
  A refactoring that a change needs is its own change before it. About 100
  to 300 changed lines is a good size; around 1000, or a diff spread across
  many files, is too large to review. Generated files do not count.
- Before detailing a change, name the technical choices that are hard to
  reverse, such as a framework, data model, or external service. Discuss
  options and a recommendation with the owner, and record the choice under
  `docs/decisions/` when its lifecycle calls for it.
- Design each next change with the owner before confirming its criteria, as
  the `design-change` skill describes.
- For each next change, define observable acceptance criteria and the checks
  that prove them. Record dependencies, risks, open questions and docs
  impact only where relevant. Docs impact is `none` unless a sentence is
  durable, not obvious from code and tests, and costly to rediscover; then
  name the file, the sentence, its guarding test and the documents checked
  for conflicts.
- Before implementation starts, the owner confirms the change's acceptance
  criteria and docs impact, in the session or an issue. Copy both into the
  PR, and ask again before changing them.
- Implement within the authorized outcome and constraints once a change has
  confirmed criteria and docs impact and no blocking questions or outstanding
  approvals. Include new plans and necessary plan edits in the implementation
  PR; a separate plan PR is optional when the owner wants it. Ask First in
  `AGENTS.md` always applies.
- Stop and ask if a change needs behavior its confirmed criteria do not cover.
- Replan when a change is too large or new evidence changes the approach.
  Refine the remaining work within the agreed scope without a separate
  approval; ask first before departing from agreed outcomes, constraints,
  confirmed criteria or docs impact.
- After a change merges, revisit the plan with the owner: what was learned,
  whether the order still holds, and which change to detail next.
- Give each change a unique ID, such as `onboarding-2`, in the branch name
  and at the start of the PR title. Link the plan and retain acceptance
  criteria and evidence in the PR. Git and GitHub track status. Remove the
  change's section in its PR and reconcile concurrent edits with the latest
  `main`. Keep the outcome if no next change is known yet; delete the plan
  when the outcome is achieved or the work is abandoned.
