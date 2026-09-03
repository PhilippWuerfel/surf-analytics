# Hardening: Remaining Work

**Status:** Active tracker; Phase 3 is next
**History:** [`docs/archive/2026_06_13-hardening/`](../archive/2026_06_13-hardening/)

## Goal

Finish the concrete security, correctness, and maintenance work identified by
the hardening audit without expanding the product or adding speculative
infrastructure.

## Working Rule

Only the phase selected with the developer is implementation scope. Review the
next phase before starting it. If code evidence conflicts with this plan,
investigate and discuss the departure rather than silently following stale
instructions.

## Remaining Phases

### Phase 3: Authentication

- Add rate limits only after choosing and approving the required dependency.
- Replace permanent verification credentials with expiring tokens.
- Make signup and resend responses avoid account enumeration.
- Cover abuse limits, token expiry, and response equivalence with focused tests.

### Phase 4: Authorization

- Close the remaining spot preference and redirect validation gaps.
- Add view-level tests for private-spot ownership and public-spot staff rules.

### Phase 5: Dead Code

- Reconfirm each candidate has no production caller before deleting it.
- Prefer deletion over adopting unused abstractions unless adoption removes
  current duplication cleanly.

### Phase 6: Duplication

- Address only demonstrated duplication that makes current changes error-prone.
- Keep template and JavaScript extraction behavior-preserving and review visible
  UI changes with the developer first.

### Phase 7: Correctness

- Add external request timeouts.
- Fix Garmin decimal parsing and naive datetime usage.
- Narrow broad exception handling and make check-to-session conversion atomic.
- Add Celery limits only with concrete task-runtime requirements.

### Phase 8: Database Work

- Measure query behavior on representative data before changing ORM paths.
- Fix confirmed N+1 queries, unbounded overlap loading, lost ordering, and
  date predicates that prevent index use.

## Exclusions

- New product features.
- Replacement monitoring infrastructure.
- PostgreSQL major-version alignment, which remains deferred until a dedicated
  upgrade is needed.
- UI or model removal without explicit approval.
- Performance or reliability safeguards without evidence of a current problem.

## Verification

- Run focused tests for each change and `make check` for each completed phase.
- Run `make smoke` for Docker, settings, or Celery configuration changes.
- Run `make typecheck` for type-heavy changes.
- Verify affected desktop and mobile flows after visible template changes.

Archive this plan when the initiative stops or all remaining phases complete.
