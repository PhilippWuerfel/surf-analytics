# Git Workflow

- Inspect branch and worktree status before changing files.
- Preserve unrelated staged, unstaged, and untracked work.
- Do not rewrite or discard changes you did not create unless explicitly asked.
- Commit, amend, push, force-push, tag, or publish only when explicitly
  requested.
- Before committing, inspect status, staged diff, relevant checks, and recent
  commit style; stage only files intended for the change.
- Follow the repository's existing commit convention rather than imposing a
  universal format.
- Never bypass hooks or required checks.
- Before landing, inspect the complete diff for accidental scope, generated
  artifacts, debug output, secrets, suppressed errors, and stale documentation.
- Use the pre-land review skill when an explicit review is requested and report
  checks that did not run.
