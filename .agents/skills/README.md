# Agent Skills

Canonical, provider-neutral workflows for this repository. OpenCode and Codex
discover this directory directly; Pi does so after project trust is granted.
Claude Code uses tracked symlinks under `.claude/skills/` so skill content
remains single-source.

## Available

- [`pre-land-review`](pre-land-review/SKILL.md): read-only review of committed and working-tree changes before merge.
- [`playwright-cli`](playwright-cli/SKILL.md): low-level browser automation for this application's UI.

Each skill follows the Agent Skills specification. Keep descriptions specific,
instructions focused, and supporting material limited to project-specific
content that cannot be replaced by an upstream documentation link.

## Trigger Checks

### `pre-land-review`

- Must trigger: "review this branch against main", "is this PR ready to land?", "review my uncommitted diff".
- Must not trigger: "fix this bug", "run the unit tests", "explain this model".
- Tools/side effects: repository reads and read-only Git inspection; no fetch, edits, or browser runs by default.
- Output: severity-ranked findings with file references and residual test risk.
- Failure case: if no requested or local base can be resolved, disclose the fallback or ask for the intended range.

### `playwright-cli`

- Must trigger: "reproduce this in the browser", "take mobile and desktop screenshots", "navigate through this form".
- Must not trigger: "run the Django tests", "review this diff", "explain this template".
- Tools/side effects: browser session and gitignored `.playwright-cli/` artifacts; server, migration, seed, and installation actions require separate intent.
- Output: routes, viewports, interactions, observed behavior, errors, and artifact paths.
- Failure case: if the CLI or running app is unavailable, stop and ask before installing or starting infrastructure.
