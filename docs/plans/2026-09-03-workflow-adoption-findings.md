# Workflow Adoption: Remaining Product Decision

**Date:** 2026-09-03
**Last reviewed:** 2026-11-11
**Status:** Deferred; the owner revisits it after owner-scoped spot uniqueness lands

## Outcome

Settle the remaining product question from workflow adoption. Spot uniqueness
was decided on 2026-11-11 (unique per owner; see the
[spot specification](../specs/spots.md)). Other findings
were resolved, moved to issues, or rejected on 2026-11-11: releases stay
tag/manual-triggered (see the
[production platform decision](../decisions/production-platform.md)), and a
separate clean-checkout onboarding run is not pursued.

## Remaining Decision

### Manual-session merge intent

Automatic enrichment occurs only during Garmin import. For manual create, edit
and spot-check conversion, `_warn_if_overlap` in `surf/views.py` shows a warning
and the entry is not saved; the [surf-log specification](../specs/surf-logs.md)
only says the user is warned. The original finding also asked whether
enrichment should ever apply to manual flows.

**Product decision needed:** keep blocking on overlap (and state it in the
specification), or warn and save; and whether enrichment stays import-only.

## Completion Criteria

- [ ] The decision is accepted, revised, or rejected with a reason, and any
  accepted behavior is recorded in the governing specification.
- [ ] Delete this plan under the [plan lifecycle](README.md#lifecycle).
