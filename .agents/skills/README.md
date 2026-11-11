# Agent Skills (vendor-neutral)

`AGENTS.md` routes repeatable procedures through this index. Load only the skill
relevant to the task; do not assume clients discover this directory automatically.

| Skill | Purpose |
|----------|---------|
| [`documentation-review`](documentation-review/SKILL.md) | semantic review of changed documentation and agent guidance |
| [`issue-creation`](issue-creation/SKILL.md) | reproduced, labeled GitHub issues from findings |
| [`playwright-cli`](playwright-cli/SKILL.md) | low-level browser automation for this application's UI |

The `status-overview` skill is not kept here. It is maintained once in
[`agent-workflow`](https://github.com/PhilippWuerfel/agent-workflow/tree/main/skills/status-overview)
and linked user-wide; its README describes installation. It detects this
repository's `deploy-production.yml` workflow and `v*` release tags and reads the
labels defined by `issue-creation`.
