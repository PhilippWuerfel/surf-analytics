# Git Workflow

## Preserve Repository State

- Inspect branch and worktree status before making repository changes.
- Preserve unrelated staged, unstaged, and untracked work.
- Do not rewrite or discard changes you did not create unless explicitly asked.

## Worktrees

- Use a dedicated worktree and task branch when concurrent work would otherwise
  share a checkout.
- Place worktrees in `.worktrees/<task>/` under the primary repository checkout.
- Make changes and run task commands from the assigned worktree. Worktrees
  isolate checkout and branch state, not external services or data; use the
  repository's documented setup when concurrent tasks need runtime isolation.
- After a task is integrated or abandoned and any needed changes are preserved,
  remove its worktree with `git worktree remove <path>`.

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
