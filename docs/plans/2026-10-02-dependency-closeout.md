# Dependency Refresh Closeout

**Date:** 2026-10-02
**Status:** Proposed implementation; planning requested, implementation pending
**Baseline:** `main` at `502856bf8a03f4cd5501ef2f211bb71d762660a3`
**Planning branch:** `docs/dependency-closeout-plan-2026-10-02`

## Outcome

Finish the dependency refresh with consistent tool/image pins, proportionate
verification of the combined revision, and an explicit disposition of remaining
image/security questions. Then return to ordinary dependency maintenance and
the separate PR 35/36 work. A permanently empty update queue is not the goal.

This replaces the September dependency-refresh plan. Merged PRs retain historical
update evidence; the [runtime rollout record](2026-09-09-runtime-rollout.md)
retains the operational migration history.

## Verified Starting Point

Read-only inspection on 2026-10-02 established:

- All ten Dependabot PRs #62–66 and #71–75 are merged. No Dependabot PR remains
  open at this checkpoint. Scientific, frontend, tooling and Actions refresh
  groups were already merged in September (#43–55).
- Root Ruff is **0.16.7**, service Ruff **0.16.9**, and the pre-commit hook
  **0.16.6**. The root requirement is exact; the service requirement is a floor.
- Both Compose files use PostgreSQL **18.6-alpine**, digest
  `sha256:77f585114c32fbca283dc835b0596f4e52b51b4c6662d7810b2f4084f60a1873`.
  Both workflows still use the previous PostgreSQL digest.
- Both Compose files use Redis **8.10.2-alpine**, digest
  `sha256:3811787313eba226a2ef38658c6ccb91cd5e110edc89c37767de373120a0e5a0`.
  The release workflow still uses **8.10.1**.
- nginx is now **1.31.0-alpine**, following the owner's merge of #71.
  [Upstream](https://nginx.org/en/download.html) listed **1.31.6 mainline** and
  **1.30.5 stable** when checked. Artifact availability and suitability still
  need verification before choosing an updated pin.
- `timezonefinder` **8.3.0** and `timezonefinder-data` **1.2026.3** are merged.
  The earlier question about whether to take the data-package split is resolved.
- Gunicorn **26.2.0** is locked and was still the latest release listed by
  [PyPI](https://pypi.org/pypi/gunicorn/json). The earlier framing-fix/exposure
  question remains; this is not evidence that all relevant fixes are present.
- Recent Dependabot update jobs succeeded, including
  [run 36377575841](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/36377575841).
  The earlier recovery blocker is resolved.
- All **76 open GitHub Dependabot alerts** were for
  `prototypes/analysis/uv.lock`, not the maintained application. This is neither
  an image scan nor a blanket security verdict.

Versions and alert counts are dated evidence. Recheck relevant facts when
resuming; do not restart a repository-wide latest-version chase.

## Scope And Boundaries

- Align Ruff and workflow service images; choose and verify a current nginx pin.
- Verify the final image and runtime boundaries affected by the merged updates.
- Resolve the remaining image/native-library and Gunicorn questions with bounded
  evidence and concrete fixes or an explicitly agreed disposition.
- Reconcile the dependency documentation and end this temporary plan.

Application refactors, mypy cleanup, HTMX major migration, prototype maintenance,
new services/scanner infrastructure, database major migrations and deployment
redesign are outside this closeout. PRs #35, #36, #58 and #61 are separate work,
not prerequisites for completing the package refresh. Production access, release
and deployment require their own approval under [AGENTS.md](../../AGENTS.md).

## Resume Without Losing Existing Work

1. Read the repository rules and inspect `git status --short --branch`,
   `git worktree list`, and the current remote PR/main state before editing.
   The planning changes may still be uncommitted: preserve them before switching
   branches. Follow the [Git workflow](../agent-rules/git-workflow.md).
2. Existing local `.worktrees/dependency-closeout/` contains **uncommitted**
   September documentation changes. Read that diff for useful evidence and
   durable documentation, but do not merge its obsolete status wholesale or
   overwrite it. This October plan is the canonical execution checklist.
3. `.worktrees/pr36-charts/` contains **uncommitted** chart/CI work; PR #35 has
   already been updated remotely. Preserve both. When #36 later lands, its new
   CI Node pin must match the then-current Docker CSS-builder version.
4. Use this task branch, or a dedicated implementation branch/worktree after
   preserving the plan, based on the merged dependency baseline above or a newer
   reviewed `main`. Record the exact implementation base.

## Work

### 1. Synchronize the existing pins

Change only the relevant entries in:

| File | Intended change |
|---|---|
| `pyproject.toml` and root `uv.lock` | Ruff to **0.16.9** |
| `services/surfhub/pyproject.toml` | Raise Ruff floor to **0.16.9**; preserve the existing requirement style |
| `services/surfhub/uv.lock` | Keep Ruff **0.16.9**; update manifest metadata if required |
| `.pre-commit-config.yaml` | `ruff-pre-commit` revision to **v0.16.9**, after confirming the upstream tag |
| `.github/workflows/ci.yml` | PostgreSQL image exactly matches Compose, including digest |
| `.github/workflows/deploy-production.yml` | PostgreSQL and Redis images exactly match Compose |

Generate lock changes with the declared uv toolchain (`uv lock --upgrade-package
ruff==0.16.9` at root; `uv lock --project services/surfhub` for service metadata).
Review the version delta and reject unrelated upgrades. If newer merged work has
already aligned Ruff, retain that reviewed version instead of downgrading it.

Verification: both lockfiles pass `uv lock --check` in their project; compare
all three Ruff pins and all Compose/workflow image references directly.

### 2. Update nginx deliberately

Start from the already merged **1.31 mainline** choice. Check current release notes,
advisories and official Alpine image manifests. Prefer a current patch in that
line if suitable; **1.31.6 is a candidate, not a pre-approved immutable target**.
Do not silently revert to 1.30 merely because the old plan used stable.
If switching release lines is warranted, present the concrete reason to the owner.

Update `docker-compose.prod.yml` with the selected version and verified
multi-platform digest together. Record the selected line and rationale in
`docs/decisions/production-platform.md` if it is a lasting maintenance choice.
Verify nginx configuration and real HTTP/TLS behavior in step 3.

### 3. Verify the combined implementation once

Use the declared Python/uv versions, locked installs, disposable test services
and synthetic data. Reuse applicable earlier evidence; rerun checks when source
or image changes invalidate them. Commands below run from the repository root
unless a project flag is given.

```bash
uv sync --locked --extra dev
uv sync --project services/surfhub --locked --extra test
uv lock --check
uv lock --project services/surfhub --check
DJANGO_SETTINGS_MODULE=surfhub.settings.testing UV_LOCKED=1 make check
uv run --no-sync ruff check .
uv run --no-sync ruff format --check .
uv run --no-sync pre-commit run --all-files
docker build --target prod -t surfhub:dependency-closeout services/surfhub
```

Pre-commit can modify files. Review any changes; do not include unrelated
formatting or suppress failures to obtain a pass.

Additional acceptance checks:

- **PostgreSQL:** start a disposable instance using the aligned image and provide
  `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_HOST` and
  `POSTGRES_PORT`; follow the database isolation rules in
  [testing guidance](../agent-rules/testing.md).
  Apply migrations to its empty database with
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing_postgres uv run --project services/surfhub --no-sync python services/surfhub/manage.py migrate --noinput`;
  run `makemigrations --check --dry-run` with the same prefix, then
  `UV_LOCKED=1 make test-postgres`. Never point these commands at production or
  an existing development data volume.
- **Redis/Celery:** use the aligned Redis image and final application image with
  a real, non-eager worker. Observe a harmless task's delivery/result and a
  retry/countdown. Use a disposable broker and avoid live notification/provider
  schedules. SQLite/eager unit tests do not cover this boundary.
- **nginx:** use the selected image, existing proxy configuration and a disposable
  local certificate. `nginx -t` must pass; HTTP must redirect to HTTPS; HTTPS
  `/health/` must return exactly 200; HSTS and nosniff must each occur once.
- **Application smoke:** verify login and a representative country/spot form;
  verify representative coastal timezone lookups (including Ericeira →
  `Europe/Lisbon`) using the merged timezonefinder/data packages in the final
  image. Add no permanent test that merely asserts a dependency version.
- **Final provider checkpoint:** `UV_LOCKED=1 make test-all` before closing the
  refresh, using the existing integration-test boundary. Record unavailable
  provider prerequisites as missing evidence, not success.

Record exact commands, revision, image IDs/digests and outcomes. PR CI must pass
on the eventual updated branch; do not trigger the deployment workflow as a test.
PR image-build success alone does not validate Compose nginx or Redis.

### 4. Close the remaining security evidence gap

Use the **final candidate image** from step 3 for one bounded image/native-library
review, with the previously used scanner approach or existing tooling. The old
Bookworm inventory predates the Trixie runtime and scientific-wheel updates.
Inspect bundled native libraries as well as OS/Python package metadata.

For relevant findings, record affected component/version, applicability to this
image and reachable functionality, available fix, action, and residual uncertainty.
Apply small available fixes and rerun affected checks. For unfixed/disputed
exposure, obtain an explicit disposition or an agreed follow-up with owner and
release condition. Neither severity alone nor a missing fixed version settles
applicability. Keep raw scan output and private operational evidence under
gitignored `data/`; retain only a concise, non-sensitive conclusion in the handoff.

For Gunicorn specifically, recheck PyPI availability and upstream framing-fix
status. Take a suitable published fix if available, with focused HTTP/build
verification. Otherwise document why the index version is retained and what
exposure remains. Repository Compose/nginx inspection establishes the intended
proxy-only/buffering boundary; actual VPS exposure needs separately approved
operator verification before production acceptance. No source fork or bypass.

### 5. Reconcile documentation and close the refresh

Use the existing September closeout draft as input for these remaining records:

- Record HTMX 1.9.12 retention and its CSRF/event migration cost in the web
  architecture decision if still applicable. A major migration is separate work.
- Document pytest-cov 7's subprocess-coverage limitation in testing guidance:
  subprocess assertions still run, but historical coverage percentages are not
  automatically comparable. Agree whether that reporting boundary is accepted
  or needs a separate targeted follow-up.
- Keep the accepted failing mypy baseline and previously observed UI defects
  separate from dependency regressions. Give retained work a concrete existing
  plan/issue destination or record an owner decision; do not add all of it as
  mandatory implementation work here.
- Keep prototype alerts outside this application's refresh. If repository-wide
  alert cleanup is desired, agree a separate maintenance/retirement task rather
  than dismissing alerts or removing prototype files as incidental cleanup.
- Correct stale dependency/runtime claims in the workflow-adoption plan. Keep
  Dependabot's remaining manual gaps explicit: vendor URL/checksum pins,
  pre-commit revisions and cross-file image/tool consistency. Grouping future
  bot PRs is optional maintenance, not a prerequisite or automatic-merge policy.

Prefer one small pin-alignment PR, with a separate nginx/security fix PR only if
its investigation introduces meaningful additional scope. This plan authorizes
no commit, push, merge, release or deployment; obtain the applicable approval.
After verified integration, remove this completed plan and its active-index row,
and update inbound references in the PR35/PR36 and workflow-adoption plans.
Use Git and existing PRs for ordinary update history.

## Completion Criteria

- [ ] Ruff root/service/hook versions agree; locks are consistent.
- [ ] PostgreSQL/Redis workflow images match Compose exactly.
- [ ] nginx target is selected, pinned and verified with configuration/TLS smoke.
- [ ] Combined application, PostgreSQL, worker, timezone and image checks pass;
  provider-check results and limitations are recorded.
- [ ] Current image/native findings and Gunicorn concerns have concrete fixes or
  an explicitly agreed disposition; outstanding production verification is named.
- [ ] Retention/coverage decisions have canonical documentation; unrelated
  follow-ups have agreed destinations rather than extending this refresh.
- [ ] Implementation is reviewed and, after approval, integrated; the active plan
  and obsolete references are removed. Future bot updates are normal maintenance.
