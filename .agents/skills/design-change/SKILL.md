---
name: design-change
description: Design the next change of a plan with the owner, from the problem to confirmed acceptance criteria. Use when a change becomes next or the owner asks to design one; do not use to implement it.
---

# Design Change

Prepare one design that the owner reviews before implementation. It is a
working draft: what is decided moves to the plan. Leave out a step that does
not apply to the change.

1. **Where to show it.** Show the design where the owner can open it and
   comment: in the client's own viewer for pages or documents, such as
   artifacts or a canvas, when it has one. Otherwise write one self-contained
   HTML file outside the repository and give the owner its path, or a
   screenshot. Keep the project's design references unchanged while
   designing; update them as part of the confirmed docs impact.
2. **Problem.** In one or two sentences, who needs what and why.
3. **Sketch.** Where users see a difference, sketch each screen at phone and
   desktop width with the states that matter, such as empty, error, and long
   text. Offer alternatives only where the choice is open. Follow the
   project's existing design references.
4. **Data.** Where the change stores data, list each field with type,
   whether it is required, and an example; mark fields a later change adds.
5. **Open questions.** Give each a proposal and its reason; the owner
   decides. Record what is deliberately left out, and decisions that belong
   to later changes.
6. **Criteria.** Propose acceptance criteria as observable behavior with the
   kind of check for each, new user-facing texts, and the docs impact, as
   `docs/plans/README.md` describes. Estimate the size and propose a split if
   it exceeds one reviewable pull request.
7. **Confirm.** Revise with the owner until the criteria and docs impact are
   confirmed and no blocking question is open. Then record them, and the
   decisions for later changes, in the plan.
