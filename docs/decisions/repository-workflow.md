# Repository Workflow

**Last reviewed:** 2026-09-04
**Status:** Accepted

## Context

A small team and coding agents need a repository that is quick to understand and
does not accumulate parallel instructions, stale plans, or a permanent record
for every implementation detail.

## Decision

Use repository-native Markdown as the workflow baseline: a concise `AGENTS.md`
map, two always-on rules, task-specific rules, a current architecture map, a
small set of decisions, topic-based specifications for stable product behavior,
optional active plans, and focused skills.

Use [`agent-workflow`](https://github.com/PhilippWuerfel/agent-workflow) as the
canonical upstream for portable guidance, document lifecycles, templates, and
shared skills. Keep Surf Analytics' local copy as the operative project rule.
Copy applicable upstream bullets verbatim and in order, and keep project facts
as clearly separated additions.

Consolidate generally useful improvements upstream first and adopt them here
selectively. Compare ordinary Git diffs; do not load remote guidance
automatically or add synchronization automation, revision metadata, or an
upstream pin.

Keep one canonical source for each concept and use progressive disclosure. Use
Git for routine history. Delete completed plans and obsolete decisions unless
their history has a specific continuing operational value. Keep provider
compatibility files as thin imports.

## Consequences

- Agents and developers start from the same inspectable sources.
- Current guidance remains small enough to read and maintain.
- Product contracts are discoverable without maintaining a duplicate system
  inventory.
- Portable improvements have one upstream formulation while project operation
  remains independent of remote state.
- Adopting new workflow structure requires evidence of a recurring need.
- Historical investigation usually requires Git.

## Alternatives

- Provider-specific instruction copies drift and create unclear ownership.
- Permanent numbered records and plan archives make current guidance harder to
  find in a fast-changing small project.
- A custom prose-policy checker adds maintenance while proving structure more
  readily than truth.
- Automatic synchronization or revision metadata would add machinery without
  removing the need for project-specific review.
