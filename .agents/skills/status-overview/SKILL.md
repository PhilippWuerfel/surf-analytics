---
name: status-overview
description: Generate an HTML overview of this repository's open work - release tag versus default branch, open PRs with CI, issues by severity and evidence labels, the remaining changes of each plan on the default branch with their pull requests, Dependabot backlog, local branches and worktrees. Use when the owner asks for an overview, status, or where work stands.
compatibility: Requires git, Python 3.14 or newer, and an authenticated GitHub CLI.
---

# Status Overview

1. From the repository root, run:

   ```sh
   python3 .agents/skills/status-overview/render.py
   ```

   Options:
   - `--no-fetch`: skip `git fetch`, for example when offline.
   - `--deploy-workflow FILE`: the deploying GitHub Actions workflow; by
     default the only `deploy*.yml` in `.github/workflows/`.
   - `--tag-pattern PATTERN`: release-tag glob; default `v*`.
   - `--output PATH`: default `status-overview.html` in the Git directory.
2. If `gh auth status` fails, tell the owner to run `gh auth login`.
3. Give the owner the printed path and summarize what needs attention: anything
   marked unavailable, a release tag missing from the default branch, failing
   CI, high-severity issues, plans marked unrecognized or needing planning,
   planned changes without a pull request, or local work not on the default
   branch.
