# Repository Workflow

**Last reviewed:** 2026-09-03
**Status:** Accepted

## Context

A small team and coding agents need a repository that is quick to understand and
does not accumulate parallel instructions, stale plans, or a permanent record
for every implementation detail.

## Decision

Use repository-native Markdown as the workflow baseline: a concise `AGENTS.md`
map, two always-on rules, task-specific rules, a current architecture map, a
small set of living decision records, optional active plans, and focused skills.

Keep one canonical source for each concept and use progressive disclosure. Use
Git for routine history. Delete completed plans and obsolete decisions unless
their history has a specific continuing operational value. Keep provider
compatibility files as thin imports.

## Consequences

- Agents and developers start from the same inspectable sources.
- Current guidance remains small enough to read and maintain.
- Adopting new workflow structure requires evidence of a recurring need.
- Historical investigation usually requires Git.

## Alternatives

- Provider-specific instruction copies drift and create unclear ownership.
- Permanent numbered records and plan archives make current guidance harder to
  find in a fast-changing small project.
- A custom prose-policy checker adds maintenance while proving structure more
  readily than truth.
