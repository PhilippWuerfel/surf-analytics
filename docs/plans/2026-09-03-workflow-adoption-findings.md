# Workflow Adoption: Remaining Product Decisions

**Date:** 2026-09-03
**Last reviewed:** 2026-11-11
**Status:** Deferred; the owner revisits both decisions after the current cleanup

## Outcome

Settle two product questions left over from workflow adoption. Other findings
were resolved, moved to issues, or rejected on 2026-11-11: releases stay
tag/manual-triggered (see the
[production platform decision](../decisions/production-platform.md)), and a
separate clean-checkout onboarding run is not pursued.

## Remaining Decisions

### 1. Global spot uniqueness

The combination of spot name and coordinates is globally unique, as enforced by
`SurfSpot` and documented in the [spot specification](../specs/spots.md). An
invisible private spot can therefore block another user from creating the same
named location.

**Product decision needed:** retain canonical global identity or scope uniqueness
to the owner. Investigate the intended sharing model before changing data,
permissions, tests or the specification. Existing code is not evidence that the
product concern was rejected.

### 2. Manual-session merge intent

The current surf-log specification and implementation agree: automatic
enrichment occurs during Garmin import, while overlapping manual logs receive a
warning. The original finding also asked whether enrichment should ever apply
to manual create/edit/conversion flows.

**Product decision needed:** explicitly retain the current scope or propose that
extension separately.

## Completion Criteria

- [ ] Each decision is accepted, revised, or rejected with a reason, and any
  accepted behavior is recorded in the governing specification.
- [ ] Delete this plan under the [plan lifecycle](README.md#lifecycle).
