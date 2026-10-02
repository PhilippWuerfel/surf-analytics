# Dependency Refresh Closeout

**Date:** 2026-10-02
**Status:** Paused at owner's request; provider timeout fixed locally, one live-provider failure and security disposition remain
**Implementation base:** `81724c483d67204d239cde8834194d77e01af491` on the planning branch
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

## Execution Checkpoint — 2026-10-02

The implementation is uncommitted on the planning branch. Remote `main` still
matches the baseline above; PRs #35, #36, #58 and #61 remain open. The September
closeout and PR36 worktrees were inspected and left untouched.

### Implemented and checked locally

- Ruff root/service/hook now agree at 0.16.9. The upstream hook tag resolves to
  `a56c0b927e6465d37cae3e97d35d4d18ab2b96cd`. Both lock checks pass. The root
  version delta is Ruff only; service metadata raises its floor without a Ruff
  downgrade.
- The owner approved Python 3.14 as the compatibility minimum. Both manifests,
  lockfiles, Ruff and mypy targets, and Python guidance now agree; the pinned
  Python 3.14.7 runtime is unchanged. Regenerating the locks changed no package
  versions beyond the existing closeout updates. The new Ruff target required
  removing one quoted annotation in `surf/services/garmin.py`; both lock checks,
  root lint/format and `make check` (531 tests) pass.
- PostgreSQL references match across both Compose files and both workflows;
  Redis references match both Compose files and release CI.
- nginx 1.31.6 Alpine is selected on the existing mainline, with verified index
  digest `sha256:df221db836e1754089190208cee7eeda94f233197056426eda74a43ab1abeac2`.
  Official manifests include linux/amd64 and linux/arm64. Release notes/advisories
  were reviewed; unchanged configuration passes `nginx -t` and real local TLS
  checks with a disposable, verified certificate (no TLS verification bypass).
- The image/native review found available fixes. Service lock changes are limited
  to Tornado 6.5.8 → 6.5.10 (6.5.9 security fixes plus its compatibility patch),
  urllib3 2.7.0 → 2.8.0 and pyproj 3.7.2 → 3.8.0 (refreshed bundled libraries). The Docker apt step now requests updated existing Debian
  packages for gzip, glibc, PCRE2, SQLite, libssh2, OpenSSL, Perl and kernel
  headers. No release line, service or application behavior was redesigned.
- `.dockerignore` excludes local `node_modules`; npm installation remains in the
  CSS-builder stage. The final image has production CSS and no copied local
  `node_modules`.
- With Python 3.14.7 and uv 0.12.10: locked root/service installs, both lock checks,
  `make check` (531 passed, six integration tests deselected), root Ruff
  lint/format and `pre-commit run --all-files` pass. Before the pyproj update,
  `UV_LOCKED=1 make test-all` passed **537 tests**, including six provider tests.
  Its final rerun after pyproj reached three completed integration tests but hit
  the attached command's 180-second timeout; no failure traceback established a
  cause. This final provider checkpoint is missing evidence, not a passing run.
  Both Compose files pass configuration validation without env-file resolution.
- The production build passed before the subsequent Python-minimum and
  annotation-only changes. Last runtime-tested local image ID/repository digest:
  `sha256:fe04990b97eaa1e7a20e35c3a48485df46791bfdb67d67341a66ccfaf6e5d74e`.
  It runs as non-root `app`. Native imports and coastal lookups pass in this
  image: Ericeira → Europe/Lisbon, Biarritz → Europe/Paris, San Diego →
  America/Los_Angeles, Sydney → Australia/Sydney.
- In the owner-approved visible Process pane, a disposable PostgreSQL instance
  passed empty-database migrations, no migration drift and **531 tests** with
  real migrations. Final-image production migrations and deploy checks passed.
  A real non-eager application worker delivered a harmless dedicated-queue task
  and a retry with a two-second countdown; results confirmed one retry and
  `eager=False`. No Beat or provider-queue consumer ran.
- The final image behind nginx passed HTTPS health **200**, HTTP **301** to HTTPS,
  one HSTS and one nosniff header, anonymous form protection, CSRF rejection,
  real login, Portugal form rendering, invalid-country non-persistence and valid
  private-spot creation/ownership. Flower returned anonymous **401** and
  authenticated **200**. This was HTTP/form verification, not a browser/JS or
  responsive-layout review. Resources used an internal Docker network, synthetic
  data and no existing volumes; all task containers/network were removed.
- Test-harness corrections are retained in private evidence: this Docker setup
  did not publish ports on an internal network, so host probes used isolated
  container addresses. The country-error assertion exposed a pre-existing UI
  defect: `spot_create.html` does not render `form.country.errors` (also absent
  at HEAD). The smoke now verifies actual non-persistence rather than assuming
  error text is shown. That UI defect was not fixed or classified as a dependency
  regression.
- HTMX retention is documented in the web architecture decision.
  Workflow-adoption guidance records the merged runtime targets and updater's
  remaining manual gaps.

### Security evidence and unresolved disposition

Trivy 0.74.0, using its refreshed database and the saved final image without a
Docker-socket or credential mount, reports 1,686 Debian package/advisory matches
(108 high, one critical; **none with a listed Debian fixed version**), six Python
vendor-metadata matches, and no Node matches. These are not unique exploitable
vulnerabilities or a clean-image verdict. Raw scans, commands, native inventory
and logs remain ignored under `data/dependency-closeout-2026-10-02/`.

- Application Tornado/urllib3 findings and the reported available Debian fixes
  are absent on rescan. Remaining Python matches are in system pip 26.2.1's
  bundled metadata, not the application's updated urllib3. pip is still
  PyPI-current: its vendored urllib3 2.7.0 remains a build/tooling exposure;
  production starts installed dependencies with `--no-sync`. No vendor patch,
  suppression or risk acceptance was applied.
- pip's msgpack uses the pure-Python fallback, not the affected native unpacker.
  Its setuptools subset has no PackageIndex or sdist implementation. Installed
  files were checked; metadata findings alone do not establish those code paths.
- Remaining OS matches include kernel headers (not an image-provided running
  kernel), build tools and utilities. `systemd-homed` is absent. Other curl,
  util-linux, ncurses and Perl findings still need bounded applicability review
  and owner disposition; absence of a listed fix is not a waiver.
- Native libraries were inventoried and queried at runtime, separately from
  package metadata. pyproj 3.8.0 now bundles PROJ 9.8.1, curl 8.22.0, SQLite
  3.53.4 and TIFF 4.7.2 instead of PROJ 9.5.1, curl 8.6.0, SQLite 3.46.1 and
  TIFF 4.6.0. Its curl still reports OpenSSL 3.2.1; PROJ network access is disabled
  by default in the tested image. The application has no user-supplied TIFF or
  PROJ grid ingestion path. These limits reduce reachable functionality, not
  prove every bundled library free of defects.
- h5py 3.16.0 and netCDF4 1.7.4 remain PyPI-current and bundle HDF5 2.0.0 and
  1.14.6 respectively. Upstream identifies HDF5 2.0.0's malformed-array issue
  [CVE-2026-26197](https://github.com/HDFGroup/hdf5/security/advisories/GHSA-gh44-7wpq-622f)
  and the <=1.14.6 zero-size-name-buffer issue
  [CVE-2026-26199](https://github.com/HDFGroup/hdf5/security/advisories/GHSA-5c6x-jmgf-f5vc),
  fixed in HDF5 2.1.0. The application's extraction reads operator-provided
  local FES files, not uploaded HDF5; the zero-size call path was not established.
  netCDF4 additionally bundles curl 8.14.1 / OpenSSL 3.5.1. Its remote dataset
  functionality is not used by the inspected extraction path. Accepting these
  residuals requires an owner decision with a trusted-data boundary and a
  wheel-update/release condition; no custom source build was introduced.
- lxml 6.1.3 reports libxml2 2.14.6 / libxslt 1.1.43. Its
  [release notes](https://lxml.de/changes-6.1.3.html) explicitly describe patched
  Linux libxslt wheels for CVE-2025-7424 and CVE-2025-11731, despite the unchanged
  version string, plus the external-parameter-entity fix. psycopg2's bundled
  libpq reports 17.11 and OpenSSL 3.5.8. Other bundled BLAS/compression libraries
  were inventoried, not exhaustively audited. The OS/Python scan does **not**
  establish bundled-library patch completeness.
- Gunicorn 26.2.0 remains PyPI-current, while upstream
  [26.2.1](https://github.com/benoitc/gunicorn/releases/tag/26.2.1) bounds chunk-size
  lines/trailers and handles malformed chunked bodies. Neither 26.2.1 nor 26.2.2
  has a PyPI artifact at this checkpoint. Compose exposes Gunicorn only to its
  container network; nginx does not disable request buffering. This intended
  boundary is not verified VPS state or blanket DoS protection. Owner acceptance
  and separately approved operator verification remain prerequisites for
  production acceptance; no source fork was taken.

### Pause checkpoint — resume only when the owner requests it

- The verbose provider rerun located the hang in the TLS handshake for
  `_get_weather_data`, which had no Requests timeout; the diagnostic run reached
  its 240-second outer limit. Both Open-Meteo calls now use a five-second connect
  timeout and a 30-second read timeout. Four regression cases failed before the
  fix and pass afterward. `make check` passes **535 tests**. No retries, skipped
  provider tests or disabled TLS verification were introduced.
- The full post-fix run completed in 26.39 seconds: **540 passed, one failed**
  (`test_real_api_get_forecast`, `APIRequestFailedError` from the weather API).
  Basic curl probes returned HTTP 200; this does not make the failed test pass.
  Next: diagnose that single failure, then establish the final provider result;
  do not restart a general dependency refresh. Evidence:
  `data/dependency-closeout-2026-10-02/provider-closeout*.log` and
  `provider-timeout-check.log`.
- Current production build passes, image
  `sha256:94aa26ffff43760a65179348cb0e18dce34d24ad9ed2c83c062e1555e26c9c0c`.
  A disposable WSGI probe using that image's Gunicorn behind unchanged nginx
  verified valid client chunks become Content-Length with no Transfer-Encoding,
  malformed chunks receive nginx 400, and incomplete bodies receive no early
  application response. TLS identity verification remained enabled. This tests
  the parser/proxy boundary, not the full Django application or actual VPS.
  Test containers/network were removed; `framing-probe.log` records exit 0.
- Gunicorn PyPI still provides 26.2.0 and no 26.2.1/26.2.2 artifacts. Native
  applicability is bounded by the inspected code: operator-provided local FES
  files, CSV-only user ingestion and no enabled PROJ network access. Next:
  consolidate the existing evidence into a concise disposition and obtain only
  necessary explicit retention/release conditions, then review the final diff.
  Do not silently turn the proxy/trusted-data assumptions into production
  verification or owner risk acceptance.
- No commit, push or deployment. No new package upgrades are planned for this
  resumption; the owner requested a pause, not background continuation.

### Remaining decisions

- Complete the native/remaining-image review and agree any unfixed exposure's
  owner, destination and release condition; do not mark this checklist complete
  from functional test success alone.
- Agree destinations for the previously accepted failing mypy baseline and
  earlier UI observations: imperial tide values/labels, manual-session duration,
  favicon, mobile password/navigation overlap, chart resize and long-email menu
  overflow. These were not reproduced here or silently promoted to dependency
  regressions. PR35/PR36 retain their existing plans. Prototype alert cleanup
  remains separate, with no alerts dismissed or prototype files removed. The
  newly confirmed pre-existing country-error display defect also needs a
  separate destination if the owner wants it addressed.
- Obtain review/publication approval and eventual branch CI. No commit, push,
  release, deployment or production access has occurred. Keep this active plan
  and inbound references until verified integration and dispositions are done.

## Completion Criteria

- [x] Ruff root/service/hook versions agree; locks are consistent.
- [x] PostgreSQL/Redis workflow images match Compose exactly.
- [x] nginx target is selected, pinned and verified with configuration/TLS smoke.
- [ ] Combined application, PostgreSQL, worker, timezone and image checks pass;
  provider-check results and limitations are recorded.
- [ ] Current image/native findings and Gunicorn concerns have concrete fixes or
  an explicitly agreed disposition; outstanding production verification is named.
- [ ] HTMX retention has canonical documentation; unrelated
  follow-ups have agreed destinations rather than extending this refresh.
- [ ] Implementation is reviewed and, after approval, integrated; the active plan
  and obsolete references are removed. Future bot updates are normal maintenance.
