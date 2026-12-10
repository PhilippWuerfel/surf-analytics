# Plans

A plan coordinates work that needs more than one pull request. Use the
current session or an issue for work that fits in one. The boundary between
document types is in the
[knowledge ownership section](../../AGENTS.md#knowledge-ownership).

## Lifecycle

- Copy [`_template.md`](_template.md) to `YYYY-MM-DD-topic.md` in this folder
  and open it as its own pull request. Merging it is the owner's
  agreement; later edits to the plan go the same way.
- Split the work into changes. A change is the work of one pull request:
  self-contained, with its tests, used by a user or a later change, and
  `main` keeps working after it merges. A refactoring that a change needs is
  its own change before it. As a guide, about 100 changed lines is a good
  size; around 1000, or a diff spread across many files, is too large to
  review. Generated files do not count. When in doubt, split smaller.
- The agent drafts each change with the owner: acceptance criteria as
  observable behavior, the check that proves each one, and a docs-impact
  recommendation. Docs impact is `none` unless a sentence is durable, not
  obvious from code and tests, and costly to rediscover; the recommendation
  then names the file, the sentence, the test that guards it, and the
  documents it was checked against for conflicts.
- Implement a change once it is in the merged plan and has no open questions.
- Stop and propose a plan edit if a change outgrows one reviewable pull
  request, needs behavior it does not ask for, or no longer fits its agreed
  docs impact.
- Give each change an ID that is unique across plans, such as `onboarding-2`,
  and name it in the branch; start the pull request title with it, as in
  `onboarding-2: Add a tour`. Git and GitHub hold its status, and the
  status-overview skill shows it. The pull request of a change
  removes its section from the plan. Before merging, update the branch from the
  latest `main` and resolve the plan against it, since parallel changes edit
  the same file; delete the plan if no changes remain.
