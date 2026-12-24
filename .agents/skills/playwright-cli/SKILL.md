---
name: playwright-cli
description: Automate and inspect this project's browser UI with playwright-cli. Use for explicit browser navigation, interaction, screenshot, responsive-layout, or UI reproduction requests; do not use for non-UI tests or static code review.
compatibility: Requires a running Surf Analytics app and playwright-cli on PATH.
metadata:
  audience: developers
  workflow: browser-automation
---

# Browser Automation

Use `playwright-cli` to inspect the running application as a user would. Prefer
the smallest flow that proves the requested behavior.

Official CLI reference: <https://github.com/microsoft/playwright-cli>

## Preconditions

1. Check whether `playwright-cli` is available.
2. Confirm the expected base URL; default to `http://localhost:8000` only when the local stack is already running. In a worktree, use the port from `docker compose port surfhub 8000`.
3. Ask before installing tools, starting containers, migrating, seeding, or creating domain data unless the user requested those actions or the worktree setup in `AGENTS.md` covers them.
4. Keep browser artifacts under `.playwright-cli/`, which is gitignored.

If the CLI is missing, stop and ask. Do not install it automatically.

## Interaction Pattern

1. Open a named session when concurrent browser work is possible.
2. Navigate to the target route.
3. Capture a snapshot before interacting.
4. Use element references from the latest snapshot rather than guessed selectors.
5. Perform one meaningful interaction at a time.
6. Snapshot again after navigation, HTMX updates, modal changes, or form submission.
7. Inspect console and network evidence when diagnosing failures.
8. Capture screenshots for visual findings or requested evidence.

Example shape:

```bash
playwright-cli open
playwright-cli goto http://localhost:8000/accounts/login/
playwright-cli snapshot
playwright-cli fill <email-ref> "<test-email>"
playwright-cli fill <password-ref> "<test-password>"
playwright-cli click <submit-ref>
playwright-cli snapshot
playwright-cli console
```

Use actual references returned by the current snapshot. Never copy placeholder
references literally.

## Project-Specific Checks

- Test authenticated pages with a dedicated development account, never a real user's credentials.
- Wait for HTMX requests and confirm the resulting DOM state.
- Verify Alpine-driven controls through their visible behavior.
- For UI changes, inspect both a mobile and desktop viewport.
- Check for horizontal overflow, clipped controls, overlapping fixed elements, unreadable contrast, and unexpected loading/error states.
- Preserve approved component locations and visual language unless the user requested a redesign.

## Safety

- Do not submit destructive forms unless deletion is the behavior under test and the data is disposable.
- Do not save credentials, storage state, traces, or screenshots outside the gitignored artifact directory.
- Do not run generic cleanup or process-killing commands.
- Close only sessions created for the current task.

## Result

Report:

- routes and viewport sizes tested;
- interactions performed;
- observed result versus expected result;
- console/network errors;
- screenshot or artifact paths;
- anything not tested and why.
