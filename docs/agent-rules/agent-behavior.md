# Agent Behavior

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific rules in [`golden-rules.md`](./golden-rules.md) and [`AGENTS.md`](../../AGENTS.md).

**Tradeoff:** Prefer understandable, easily reviewed changes over speculative completeness.

## 1. Think before coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — do not pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.
- For boundaries listed under `Ask First` in [`AGENTS.md`](../../AGENTS.md), pause
  before proceeding.

## 2. Simplicity first

**Solve the current need with the smallest understandable change.**

- Treat agreed steps and owner-provided operating conditions as constraints,
  not suggestions. Do not silently expand or replace them.
- Use existing tools and scripts first. Fix concrete defects there rather than
  building a parallel workflow.
- Do not invent scale, active users, availability requirements or future needs.
  No speculative workarounds, rollback automation or configurability.
- Prefer short, linear code and ordinary commands. Avoid helper functions and
  script scaffolding for a few one-off steps; keep data flow explicit.
- Explain concrete risks briefly and agree any resulting change before acting.
  A concern is not permission to redesign the agreed approach.

Success means the owner can understand each step and review the change quickly,
not that every conceivable scenario has a prepared solution.

## 3. Surgical changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it unless asked.

When your changes create orphans:

- Remove imports, variables, and functions that **your** changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: every changed line should trace directly to the user's request.

## 4. Goal-driven execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:

- "Add validation" → write tests for invalid inputs, then make them pass
- "Fix the bug" → write a test that reproduces it, then make it pass
- "Add protected action" → include authenticated and unauthenticated test paths, then implement server enforcement
- "Refactor X" → ensure tests pass before and after

For multi-step tasks, state a brief plan:

```txt
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

## Done criteria

These guidelines are working if: fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.
