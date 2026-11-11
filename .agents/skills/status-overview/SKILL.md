---
name: status-overview
description: Generate a read-only HTML overview of this repository's open work - release tag versus default branch, open PRs with CI, issues by severity and evidence labels, active plans, Dependabot backlog, local branches and worktrees. Use when the owner asks for an overview, status, or where work stands; do not use for code review or implementation.
compatibility: Requires git, Python 3.11 or newer, and a GitHub CLI authenticated with access to PhilippWuerfel/agent-workflow.
metadata:
  audience: developers
  workflow: read-only-report
---

# Status Overview

Runs the shared status script from `PhilippWuerfel/agent-workflow`, pinned to a
reviewed commit. The page is a view on existing sources: never edit it or copy
findings into it.

## Steps

1. From the repository root, run:

   ```sh
   PIN=f38532239fead0153fe2068075d1df88e253a25b
   script=$(gh api -H "Accept: application/vnd.github.raw" \
     "repos/PhilippWuerfel/agent-workflow/contents/skills/status-overview/render.py?ref=$PIN") \
     && python3 -c "$script"
   ```

   Add `--no-fetch` when offline, `--deploy-workflow FILE` when
   `.github/workflows/` does not contain exactly one `deploy*.yml`, and
   `--tag-pattern PATTERN` when release tags do not match `v*`.
2. If it fails, give the owner the concrete fix:
   - `gh auth status` fails: run `gh auth login`.
   - `HTTP 404`: the account cannot read `PhilippWuerfel/agent-workflow`, or
     the pin is not a commit there.
   - `python3` is missing or older than 3.11: install Python 3.11 or newer.
3. Give the owner the printed path and summarize what needs attention: a release
   tag missing from the default branch, failing CI, high-severity issues, stale
   plans, or local work not on the default branch.

## Updating

Review the changes to `skills/status-overview/` in agent-workflow since the
pinned commit, then replace the pin.
