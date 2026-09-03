# Implementation Plan (Phased Rollout)

Part of the [hardening initiative](00-overview.md). Sequences the findings from
[`01-security.md`](01-security.md), [`02-dry-and-dead-code.md`](02-dry-and-dead-code.md), and
[`03-best-practices.md`](03-best-practices.md), ordered by risk-reduction per unit of effort.

Each phase is an independently shippable PR that must pass `make check` (lint + format + tests),
and `make smoke` (Docker build + stack up + health) where it touches Docker/settings/nginx. Group
commits per phase.

---

## Phase 1 — Critical settings & secrets 🔴 (small, highest impact) — ✅ DONE (2026-06-14)

**Findings:** S1, S2, S3, S4, A4 (password length). **Files:** `settings/{base,production,
development,testing}.py`, `.envs/.app.prod.example`, `nginx/prod/surfpulse.conf`, ADR-032.

> Implemented: `SECRET_KEY` fail-loud in prod (dev/test fallback), `_envbool` parser with
> secure-by-default SSL/cookie flags, `SECURE_PROXY_SSL_HEADER` + full HSTS, nginx HSTS header
> fixed on both vhosts, password min length 12. `make check` + `make smoke` green;
> `manage.py check --deploy` clean (only the expected short-test-key W009). ADR-032 added.

1. **S1** — `SECRET_KEY` fail-loud in prod (remove `base.py` default; guard in `production.py`).
2. **S2** — `_envbool` parser; default `SECURE_SSL_REDIRECT=1` + secure cookie defaults.
3. **S3** — uncomment/set `SECURE_PROXY_SSL_HEADER`, `SECURE_HSTS_INCLUDE_SUBDOMAINS`,
   `SECURE_HSTS_PRELOAD`; drop deprecated `SECURE_BROWSER_XSS_FILTER`.
4. **S4** — fix + enable the nginx HSTS header on both vhosts.
5. **A4** — `MinimumLengthValidator` min 12; bump `.app.prod.example` `SECURE_HSTS_SECONDS` to
   `31536000` (keep the "increase once verified" comment).

**Acceptance:** prod boot with no `SECRET_KEY` raises `ImproperlyConfigured`; `curl -I` on the
deployed site returns `Strict-Transport-Security`;
`uv run python manage.py check --deploy --settings=surfhub.settings.production` reports no
high-severity warnings.

---

## Phase 2 — Supply-chain & container hardening 🔴🟠 — ✅ DONE (2026-06-14, scoped per maintainer)

**Findings:** D1 ✅, D5 ✅. **D2 rejected**, **I3 rejected** (see below). **Files:** `Dockerfile`,
`pyproject.toml`, `uv.lock`.

1. **D1 (done)** — gunicorn is now a tracked project dependency (`gunicorn>=23.0`, resolved in
   `uv.lock`), and the build-time `RUN uv add gunicorn` is removed. Floor specifier (not a hard
   pin) so `uv lock`/dependabot keep it fresh — the real fix was *tracking* it in the lock instead
   of pulling it unpinned/untracked at build time.
2. **D5 (done)** — `django-browser-reload` (which wasn't even wired into Django) and `debugpy`
   moved into the `dev` dependency group. The builder stage now runs
   `uv sync --frozen --no-default-groups`, so dev tooling never reaches the prod image; dev/test
   stages re-sync and pull the group back in.
3. **D2 (rejected by maintainer)** — keep `ghcr.io/astral-sh/uv:latest`. Pinning the *build
   toolchain* means manual bumps for marginal gain; a bad release breaks the build immediately
   (caught at build time, never reaches prod runtime). Maintainer prefers freshness; never been
   bitten.
4. **I3 (rejected by maintainer)** — dev compose ports stay published as-is; local dev was working
   fine and the localhost-only binding adds little on a laptop behind NAT.
5. **D3 (deferred)** — Postgres major alignment not done in this phase. Still open.

> **Build-time fix (regression from Phase 1 S1):** prod `collectstatic` ran with production
> settings, which now hard-fail without `SECRET_KEY`. Fixed by scoping a throwaway
> `SECRET_KEY` to that one `RUN` (not persisted as an image ENV; real key still injected at
> runtime via `env_file`). This was the cause of the failed CI build.

> The unused development observability stack and public `/metrics` endpoint were subsequently
> removed under ADR-033. Flower auth is **already handled** — no change.

**Acceptance:** `make smoke` passes; `gunicorn` resolves from the lock (not `uv add`); the accepted
`ghcr.io/astral-sh/uv:latest` exception is documented; the prod image no longer contains
`django-browser-reload`.

---

## Phase 3 — Auth hardening 🟠

**Findings:** A1, A2, A3, A4 (admin token). **Files:** `pyproject.toml`, `settings/base.py`,
`users/{models,views,admin}.py`, `users/urls.py`, tests.

1. **A1** — add `django-axes` (login lockout) + `django-ratelimit`; throttle `password_reset` and
   `resend_verification_email` per-IP/per-email. Enable the Redis `CACHES` backend
   (`production.py:77-82`) for ratelimit.
2. **A2** — replace the stored token with a signed, time-bound token (recommended) or add
   `email_verification_sent_at` + expiry check.
3. **A3** — generic, identical responses on resend-verification and signup.
4. **A4** — `email_verification_token` → `readonly_fields` in admin.

**Acceptance + tests:** lockout after N failed logins; expired/stale token rejected; enumeration
responses identical for existing vs non-existing email.

---

## Phase 4 — Authorization fixes 🟡

**Findings:** Z1, Z2, Z3 + testing gap #1. **Files:** `surf/views.py`, `surfhub/urls.py` (or
nginx), tests.

1. **Z1** — add the `can_view_spot` guard to `spot_favorite_toggle` and `spot_notes_save`.
2. **Z2** — validate `Referer` with `url_has_allowed_host_and_scheme` in `spot_check_delete`.
3. **Z3 (partial)** — `/metrics` was removed under ADR-033. `/health/` remains public because
   production Compose and deployment checks depend on its non-sensitive response.
4. **Tests** — non-owner rejected from edit/delete/CSV/preferences on a private spot;
   `can_edit_spot` staff-only rule.

---

## Phase 5 — Dead code removal ⚪ (low risk, high signal)

**Findings:** X1–X11 (X12/X13 excluded — see below). Resolve each; remove tests only when their
subject is deleted (X4, X7, X9). Run `make check` after each deletion. This phase should
**shrink** the test surface.

X5/X6 carry a delete-vs-adopt choice — see Open Questions; default to delete X6, adopt X5.

---

## Phase 6 — DRY refactors 🟡

**Findings, in order:** R1 (form/widget constant) → R3, R4 (template component reuse) → R5/R6/R7
(constant/field-list/field-map dedup) → R8 (JS) → **R2 (create/edit partials — needs maintainer
confirmation per the UI-change rule)**. → O1, O2, O3 (extractions). Each is behavior-preserving;
rely on existing tests + `make smoke` for template changes. Remember: edit only
`theme/static_src/`, never `theme/static/`.

---

## Phase 7 — Robustness & correctness 🟠

**Findings, in order:** B1 (timeouts) → B2 (`_parse_float` + test) → B4 (`timezone.now()`) →
B3 (narrow excepts) → T1 (atomic convert + test) → T2 (Celery time limits). Add tests per gaps
#2 and #4.

---

## Phase 8 — ORM / performance 🟡 (measure first)

**Findings:** P-ORM2 (date-range index fix) → P-ORM3 (bounded overlap window) → P-ORM1 (N+1) →
P-ORM4/P-ORM5 → M-1/M-2 (constants/logging). Profile before/after on a seeded DB; these are
perf-correctness, not behavior changes.

---

## Open questions (decide before the relevant phase)

1. **Rate limiting library (A1, Phase 3):** `django-axes` vs `django-ratelimit` vs both.
   *Recommendation: both.*
2. **Verification token strategy (A2, Phase 3):** stateless signed token vs `email_verification_
   sent_at` timestamp. *Recommendation: stateless signed token.*
3. **Postgres major bump (D3, Phase 2):** bump to 17 now (cheap, no data) vs defer.
   *Recommendation: bump now.*
4. **Dead code delete-vs-adopt (X5/X6, Phase 5):** adopt `ensure_forecast_fresh` (DRY win), delete
   `WeatherRow` (track typing cleanup separately). Confirm.
5. **UI-touching changes (X12 `best_sea_level_any`, R2 create/edit templates):** require explicit
   confirmation per `AGENTS.md`.

## Documentation updates (in the same PRs that change behavior)

- **`docs/decisions/`**:
  - ADR-032 already records the production security posture.
  - ADR-033 is reserved for the subsequently adopted Sentry/observability decision.
  - Add an auth-hardening ADR using the next available number only when Phase 3 decisions are made.
  - Do not add the rejected blanket ban on `:latest` images. The accepted
    `ghcr.io/astral-sh/uv:latest` exception remains documented in Phase 2 above.
- **`docs/SPEC.md`** — update the auth/verification flow (token expiry, generic messages) and any
  preference-endpoint behavior touched by Z1.
- **`README.md`** — note the new `dev` dependency group and the required prod env vars.
- Move `docs/plans/2026_06_13-hardening/` to `docs/archive/` once implemented (planning convention).

## Verification (every phase)

- `make check` — the pre-commit gate.
- `make smoke` — for any Docker/settings/nginx change.
- `uv run python manage.py check --deploy --settings=surfhub.settings.production` — Phase 1.
- Trivy scan on the built prod image (new CI step, I6) — target zero HIGH/CRITICAL.

## Acceptance Criteria (initiative-level)

- No insecure secret/SSL/HSTS defaults; `--deploy` check clean.
- gunicorn pinned via lock; image policy documented, including the accepted uv exception.
- Auth endpoints rate-limited; verification tokens expire; no account enumeration.
- Z1 authorization gap closed; view-layer authz tests pass.
- X1–X11 dead code removed; `make check` green with a smaller codebase.
- R1–R8 dedup landed with no behavior change.
- External calls have timeouts; no naive datetimes; Celery has time limits.
