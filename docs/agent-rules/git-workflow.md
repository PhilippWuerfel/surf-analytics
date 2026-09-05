# Git Workflow

## Preserve Repository State

- Inspect branch and worktree status before making repository changes.
- Preserve unrelated staged, unstaged, and untracked work.
- Do not rewrite or discard changes you did not create unless explicitly asked.
- Use worktrees and isolated backing services when concurrent tasks would
  otherwise share mutable state.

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

## Before Landing

- Run verification appropriate to the changed boundary.
- Review the complete diff for accidental scope, generated artifacts, debug
  output, secrets, suppressed errors, and stale documentation.
- Use the pre-land review skill when an explicit review is requested.
- State which checks ran and which could not run.
