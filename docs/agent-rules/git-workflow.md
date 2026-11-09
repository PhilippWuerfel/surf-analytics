# Git Workflow

## Preserve Repository State

- Inspect branch and `git status` before making repository changes.
- Preserve unrelated staged, unstaged, and untracked work.
- Do not rewrite or discard changes you did not create unless explicitly asked.

## Commits And History

- Commit, amend, push, force-push, tag, or otherwise publish only when explicitly
  requested and allowed by repository policy.
- Before committing, inspect status, staged diff, relevant checks, and recent
  commit style.
- Stage only files intended for the change.
- Follow the repository's existing commit convention; do not impose a universal
  format.
- Do not amend published commits or force-push protected branches without
  explicit approval.
- Never bypass hooks or required checks merely to complete an operation.

## Issues

- Keep one independently fixable problem per issue; one fix closes it.
- Before creating an issue, reproduce the problem yourself in isolation, for
  example in a rolled-back transaction or a temporary copy, never by changing
  real data. Drop findings that do not reproduce, or record why they could not
  be tested.
- Each issue states the summary, **steps to reproduce** that another person can
  follow (commands or clicks, with the expected and actual result), the
  evidence, its limits, and a possible next step.
- Label severity and evidence, and optionally area:
  - `severity:high`, `severity:medium`, `severity:low`: how strongly users or
    operations are affected.
  - `evidence:reproduced`: executed, with a measurement, log, or tool output.
  - `evidence:observed`: seen or reported, not reproduced.
  - `evidence:code-read`: derived from source only, never executed.
  - `area:mobile`, `area:security`, `area:maintenance`.
- Create issues only after the owner approved the list.

## Before Landing

- Run verification appropriate to the changed boundary.
- Review the complete diff for accidental scope, generated artifacts, debug
  output, secrets, suppressed errors, and stale documentation.
- Use the pre-land review skill when an explicit review is requested.
- State which checks ran and which could not run.
