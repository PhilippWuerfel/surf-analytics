# Hardening Initiative — Overview & Index

**Status:** Proposed — awaiting per-phase implementation
**Date:** 2026-06-13
**Branch:** `hardening`

## Context

surf-analytics is about to be exposed on a public VPS (`surfpulse.eu`). Before that, this
initiative audits and hardens the deployment (secrets, transport, auth, supply chain,
containers), removes dead code, eliminates DRY violations, and fixes robustness/correctness
issues. The project is **early-stage — no users, no legacy constraints** (`CLAUDE.md`), so
breaking changes, dependency swaps, and schema changes are all acceptable; this is the cheapest
time to fix structural issues.

The audit was originally one document; it is split here into per-topic documents so each can be
reviewed and executed independently.

## Scope

- **Security** — Django settings, authentication/authorization, dependency & image versions,
  container/nginx/CI configuration. → [`01-security.md`](01-security.md)
- **DRY & dead code** — unused functions/modules, duplicated logic and templates.
  → [`02-dry-and-dead-code.md`](02-dry-and-dead-code.md)
- **Coding best practices** — ORM/perf, error handling, timezone correctness, transactions,
  Celery config, testing gaps. → [`03-best-practices.md`](03-best-practices.md)
- **Rollout** — phased execution order, open decisions, doc updates, acceptance criteria.
  → [`04-implementation-plan.md`](04-implementation-plan.md)

## Out of Scope

- New product features (recommendations engine — see `docs/ROADMAP.md`).
- The observability stack itself (Grafana/Prometheus/Alloy/Loki) — **currently not deployed**
  (dev-only, absent from `docker-compose.prod.yml`). Re-hardening it is deferred until it's
  actually in use; see the deferred note in `01-security.md`.
- Penetration/load testing (recommended as a follow-up).

## How this was audited

Every finding was verified by reading the named `file:line`, or by `grep` across the tree
(dead-code claims). Resolved dependency versions came from the committed
`services/surfhub/uv.lock`. Severity reflects risk for a **public, single-tenant** deployment
with no users yet. Anything that could not be fully verified is marked **(verify)**.

## Severity legend

🔴 Critical · 🟠 High · 🟡 Medium · ⚪ Low

## Headline takeaway

**The object-level authorization model is mostly solid** — session and spot-check views all
filter by `user=request.user` in the query itself, so there's no IDOR on core objects. The real
exposure is concentrated in **deployment configuration** (secrets, TLS/HSTS headers, supply-chain
pinning) and **auth-flow hardening** (token expiry, account enumeration, rate limiting), plus a
meaningful amount of dead code and duplicated form/template markup.

Finding counts after corrections: Security — 2 🔴, 6 🟠, 4 🟡, 6 ⚪. DRY/dead-code — 13 dead-code
items, 8 DRY violations, 3 over-long functions. Best-practices — 4 robustness, 5 ORM/perf,
2 transaction/Celery, plus maintainability and testing gaps.

## Verified safe — no action needed

Documented so we don't re-investigate:

- **Object ownership:** `session_detail/edit/delete/bulk_delete`, `spot_check_*`, and
  `convert_spot_check_to_session` all filter by `user=request.user` in the query. No IDOR.
- **Spot view/edit/delete/CSV/preferences** all call `can_view_spot`/`can_edit_spot`
  (the only two exceptions are finding **Z1** in `01-security.md`).
- **CSRF:** no `csrf_exempt` anywhere; state-changing endpoints use `require_http_methods(["POST"])`.
- **SQL injection:** the only raw cursors are in two management commands, both fully
  parameterized with `%s`. No `.raw()`/`.extra()`/string-formatted SQL.
- **XSS:** the single `mark_safe` wraps a `reverse()` URL, not user input. `forecast_json`
  rendered into an Alpine attribute is server-generated numeric/label data and autoescaped.
- **Session fixation:** standard Django `LoginView` cycles the session key on login.
- **CSV upload:** extension check + 5 MB cap + UTF-8 decode + stdlib `csv.DictReader`.
- **Real-secret hygiene:** `.app.prod`, `.postgres.prod`, `.backup` are gitignored; only the
  `CHANGE_ME` `.example` placeholders are committed.
- **Already-pinned images:** `python:3.12.3-slim`, `node:22-slim`, `postgres:15-alpine`,
  `redis:7-alpine`, `nginx:1.27-alpine`, `grafana/loki:3.5.1`.
- **Good patterns to preserve:** `merge_spots` wraps its writes in `transaction.atomic`;
  `WeatherData.create_from_*` use `bulk_create(update_conflicts=True)`; `_collect_log_weather`
  replaced per-entry queries with one bulk query + binary search; list/session views use
  `select_related("surfspot")` and `annotate_favorites` uses an `Exists` subquery.

## Document index

| Doc | Topic |
|-----|-------|
| [`01-security.md`](01-security.md) | Secrets, transport, auth, authorization, supply-chain, containers |
| [`02-dry-and-dead-code.md`](02-dry-and-dead-code.md) | Dead code, DRY violations, over-long functions |
| [`03-best-practices.md`](03-best-practices.md) | Robustness, ORM/perf, transactions/Celery, testing gaps |
| [`04-implementation-plan.md`](04-implementation-plan.md) | Phased rollout, decisions, doc updates, acceptance |
