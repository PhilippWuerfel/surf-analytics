---
name: status-overview
description: Generate a visual HTML overview of the project's current state from git and GitHub. Use when the owner asks for an overview, status, or where work stands; do not use for code review or implementation.
compatibility: Requires git, python3 and an authenticated GitHub CLI.
metadata:
  audience: developers
  workflow: read-only-report
---

# Status Overview

Generate the page, then summarize it. The page is a view on existing sources,
not a document: open work lives in GitHub issues and active plans, so never
edit the generated file or copy findings into it.

## Steps

1. Run `python3 .agents/skills/status-overview/render.py` from the repository
   root. Pass `--no-fetch` to skip `git fetch` when offline.
2. Give the owner the printed path, `data/status/overview.html` (gitignored).
3. Summarize in a few lines what needs attention: a deploy tag missing from
   `main`, red CI, high-severity issues, stale plans, or local work not on `main`.

Publish the page elsewhere only when the owner asks for it.

## Issue Labels

The page groups issues by their `severity:*` and `evidence:*` labels, as
defined in the [issue rules](../../../docs/agent-rules/git-workflow.md#issues).
Issues without these labels appear as unrated.
