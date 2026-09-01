# PR 2 - Canonical Agent Guidance

**Status:** [In review (#33)](https://github.com/PhilippWuerfel/surf-analytics/pull/33)
**Branch:** `agent-dx/canonical-guidance`
**Base:** latest `main`
**Source material:** `219d143` and the agent-only portions of `b74d4d5`

## Goal

Provide a concise, testable, provider-neutral development experience with one canonical source for each instruction or workflow.

## Supported Clients

| Client | Canonical instruction discovery | Canonical skill discovery | Adapter needed |
|---|---|---|---|
| OpenCode | `AGENTS.md` | `.agents/skills/` | No |
| Codex CLI/IDE/Desktop | `AGENTS.md` | `.agents/skills/` | No |
| Pi | `AGENTS.md` | `.agents/skills/` after project trust | No |
| Claude Code | `CLAUDE.md` | `.claude/skills/` | Yes |
| ChatGPT coding surfaces | Surface/project dependent | Standalone or plugin skill support | Document boundary only |

Generic ChatGPT web conversations are not assumed to read the local repository automatically.

## Canonical Structure

```text
AGENTS.md
docs/agent-rules/
.agents/skills/
CLAUDE.md
.claude/rules/
.claude/skills/
```

- `AGENTS.md` owns always-relevant project instructions and routes task-specific guidance.
- `docs/agent-rules/` owns deeper implementation rules that are useful to humans and agents.
- `.agents/skills/` owns executable/repeatable workflows.
- Claude-specific files import or symlink canonical content; they do not restate it.
- Do not add `.opencode`, `.codex`, or `.pi` project configuration unless a concrete unsupported capability requires it.

## Required Changes

### Root Instructions

- Make `AGENTS.md` self-contained for repository-essential behavior.
- Remove the dependency on an untracked user-level `AGENTS.md` for mandatory rules.
- Keep personal preferences in user-level configuration, not the repository.
- Keep the file concise; retain commands, non-obvious architecture, safety constraints, and routing.
- Route reviews to the canonical review skill, not to a duplicate workflow.
- Add `make seed-dev-data` only in PR 3 when that command is safe and stable.

### Claude Compatibility

- Change `CLAUDE.md` to use an explicit `@AGENTS.md` import.
- Keep `.claude/rules/` only where Claude path scoping adds value.
- Make each path-scoped rule import the matching canonical rule rather than relying on a Markdown link.
- Expose canonical skills to Claude through symlinked `.claude/skills/<name>` entries where repository/platform support is verified.
- Remove the legacy `.claude/commands/review.md`; it collides with Claude Code's built-in `/review`. Use the canonical `pre-land-review` skill explicitly.
- Do not delete `.claude/` while Claude Code remains a supported client.

### Review Workflow

- Make `.agents/skills/pre-land-review/SKILL.md` the single canonical review implementation.
- Remove `docs/agent-workflows/review.md` rather than maintaining a second full copy.
- Update documentation governance and the root routing table accordingly.
- Honor an explicitly supplied base/range before applying defaults.
- Prefer local `main`/tracking refs for a read-only review.
- Treat `git fetch` as optional network/state-changing work, not an automatic read-only step.
- Clearly report committed, staged, unstaged, and untracked scope.

### Skill Quality

- Keep each skill focused on one job.
- Use Agent Skills standard frontmatter only for canonical metadata: `name`, `description`, `license`, `compatibility`, `metadata`, and experimental `allowed-tools` only when portability is documented.
- Prefer host permission configuration over `allowed-tools` for hard enforcement.
- Make descriptions specify both positive and negative trigger boundaries.
- Keep `SKILL.md` concise and move only genuinely useful detail into focused references.
- Prefer instructions over scripts; use scripts only for deterministic operations.

### Playwright Guidance

- Remove the copied generic Playwright reference library unless a versioned provenance and update process is added.
- Retain a concise project browser-automation skill covering availability checks, safe sessions, snapshot-first interaction, authentication, artifact paths, and links to official CLI documentation.
- Do not include destructive generic cleanup recipes.
- Keep installation behind explicit user approval.

## Files to Remove or Exclude

- `docs/agent-setup-audit.md`: temporary migration history, not active guidance.
- `docs/agent-workflows/review.md`: duplicate of the canonical skill.
- `.claude/commands/review.md`: obsolete adapter that conflicts with Claude Code's built-in command.
- Most `.agents/skills/playwright-cli/references/*`: copied upstream reference material that will drift.
- Old Claude-specific audit/setup files already removed by the source branch should remain removed if no current source references them.

## Skill Trigger Evaluation

For each skill, record at least:

- Three prompts that must trigger it.
- Three neighboring prompts that must not trigger it.
- Required tools and side effects.
- Expected output artifacts.
- One failure or missing-prerequisite case.

The E2E and visual skills are finalized in PRs 3 and 4. PR 2 establishes only their governance and shared browser skill foundation.

## Verification Matrix

- OpenCode reports `AGENTS.md` and `.agents/skills` as discoverable.
- Codex can summarize the active instruction chain and list repository skills.
- Pi startup reports the root context file and, after trust, repository skills.
- Claude `/context` reports `CLAUDE.md`, and its imported `AGENTS.md` guidance is visible.
- Claude lists symlinked project skills.
- A review prompt invokes only the canonical review workflow.
- A generic unit-test request does not trigger browser E2E behavior.
- No canonical document depends on machine-specific home-directory files.

Do not install clients or validators as part of this PR without maintainer approval. Run checks only for clients already available in the development environment.

## Acceptance Criteria

- Every recurring instruction has exactly one canonical implementation.
- `AGENTS.md` is self-contained and remains concise.
- OpenCode, Codex, and Pi work without provider-specific repository duplication.
- Claude Code receives the same content through explicit imports/symlinks.
- Skills use progressive disclosure and precise trigger descriptions.
- Historical audit material and duplicated generic references are absent.
- Documentation clearly states the ChatGPT discovery boundary.
