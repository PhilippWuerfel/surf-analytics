# Dependency Refresh Closeout

**Date:** 2026-10-02
**Status:** Local dependency work and security assessment complete; final review, CI and integration pending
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

These are historical starting-point versions and alert counts. The execution
checkpoints below record the updates and their verification; do not restart a
repository-wide latest-version chase.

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

1. Inspect branch/worktree state and current remote PR/main state before further
   changes. Follow the [Git workflow](../agent-rules/git-workflow.md).
2. Continue on the planning branch. Implementation is committed as `55bc2b8`,
   testing follow-up as `1a9b2b7`, and security-assessment guidance as `33442c4`.
3. Leave the September closeout and PR35/PR36 worktrees untouched. Their separate
   work is not part of this closeout. When #36 lands, its CI Node pin must match
   the then-current Docker CSS-builder version.

## Work

The checklist below records the agreed work. Steps 1–4 have been carried out
with the evidence and limits recorded below; they are not instructions to repeat
completed checks for this documentation update. Final review and integration
remain under step 5.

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
  refresh. This target explicitly opts into live-provider checks under the
  [testing rules](../agent-rules/testing.md); it does not provision services.
  This checkpoint passed on the content committed as `1a9b2b7`.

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
- Track the existing mypy diagnostics and seven retained UI observations in
  the separate [known-issues follow-up](2026-10-02-known-issues-follow-up.md).
  That plan preserves sources, reproduction steps and verification criteria;
  implementing it is not part of this dependency refresh.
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

Implementation is committed as `55bc2b8`, followed by testing changes in
`1a9b2b7` and the owner-approved security-assessment rule in `33442c4`. At this
reconciliation, remote `main` still matches the baseline above, the remote task
branch contains `33442c4`, and no open PR exists for that branch. The separate
worktrees remain untouched. No production access or deployment was performed
for this assessment.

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
  cause. That run did not pass; the later completed provider checkpoint is
  recorded under **Final testing checkpoint** below. Both Compose files pass
  configuration validation without env-file resolution.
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

### Security evidence

Trivy 0.74.0, using its refreshed database and the saved image without a
Docker-socket or credential mount, reports 1,686 Debian package/advisory matches
(108 high, one critical; **none with a listed Debian fixed version**), six Python
vendor-metadata matches, and no Node matches. These are not unique exploitable
vulnerabilities or a clean-image verdict. Raw scans, commands, native inventory
and logs remain ignored under `data/dependency-closeout-2026-10-02/`.
`trivy-final-report.json` identifies config digest
`sha256:8bc9ac940b17af3a11af0d732a1cfec4d48b968230a400d8972cbadae7f51cd1`;
`build-prod-final.log` maps it to image index `fe04990…` above. This is not a
scan of the later `94aa26…` build or any subsequent rebuild.

- Application Tornado/urllib3 findings and the reported available Debian fixes
  are absent on rescan. Remaining Python matches are in system pip 26.2.1's
  bundled metadata, not the application's updated urllib3. pip was PyPI-current
  at the package checkpoint; its vendored urllib3 2.7.0 remains a tooling
  residual. Production starts installed dependencies with `--no-sync`, not pip.
  No application path to this vendored copy was identified. No vendor patch or
  scanner suppression was applied.
- pip's msgpack uses the pure-Python fallback, not the affected native unpacker.
  Its setuptools subset has no PackageIndex or sdist implementation. Installed
  files were checked; metadata findings alone do not establish those code paths.
- The only critical match is for `linux-libc-dev` 6.12.111-1: kernel headers,
  not an image-provided running kernel. This says nothing about VPS kernel
  security. `systemd-homed` is absent. The inspected util-linux 2.41.5, libacl
  2.3.2, ncurses 6.5 and Perl 5.40.1 findings involve privileged mount/ACL
  operations, `infocmp`, or Perl parsing; no corresponding application path was
  found. Build tools remain installed, so this is not an image-minimization claim.
- Debian curl 8.14.1-2+deb13u5 is used for local HTTP healthchecks and fixed HTTPS
  asset downloads during builds. The examined high findings require SSH,
  STARTTLS, Negotiate authentication or cross-transfer proxy-auth reuse, not
  these inspected calls. No relevant path was identified for those findings;
  this is not an exhaustive dismissal of every curl advisory. No Debian fixed
  version was listed in the saved scan.
- Native libraries were inventoried and queried at runtime, separately from
  package metadata. pyproj 3.8.0 now bundles PROJ 9.8.1, curl 8.22.0, SQLite
  3.53.4 and TIFF 4.7.2 instead of PROJ 9.5.1, curl 8.6.0, SQLite 3.46.1 and
  TIFF 4.6.0. Its curl still reports OpenSSL 3.2.1; PROJ network access is disabled
  by default in the tested image. The application has no user-supplied TIFF or
  PROJ grid ingestion path. These limits reduce reachable functionality, not
  prove every bundled library free of defects.
- h5py 3.16.0 and netCDF4 1.7.4 were PyPI-current at the package checkpoint and
  bundle HDF5 2.0.0 and 1.14.6 respectively. Upstream identifies HDF5 2.0.0's
  malformed-array issue
  [CVE-2026-26197](https://github.com/HDFGroup/hdf5/security/advisories/GHSA-gh44-7wpq-622f)
  and the <=1.14.6 zero-size-name-buffer issue
  [CVE-2026-26199](https://github.com/HDFGroup/hdf5/security/advisories/GHSA-5c6x-jmgf-f5vc),
  fixed in HDF5 2.1.0. The application's extraction reads operator-provided
  local FES files, not uploaded HDF5; the zero-size call path was not established.
  netCDF4 additionally bundles curl 8.14.1 / OpenSSL 3.5.1. Its remote dataset
  functionality is not used by the inspected extraction path. The owner
  confirmed direct AVISO downloads through their account; Celery reads these
  operator-provided files through the read-only mount. Users cannot upload FES
  files through the application. No concrete external attack path was found.
  Celery is not a security sandbox, and native faults remain possible; neither
  fact establishes a need for a custom build or further investigation here.
  PR #61 proposes validation of tide data and extraction behavior, not a fix to
  HDF5; it remains separate work, not a security prerequisite for this refresh.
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
  boundary is not verified VPS state or blanket DoS protection. The owner-agreed
  disposition below retains the published package without a source fork;
  operator verification of actual ingress remains a production acceptance check.

### Final testing checkpoint

- Both Open-Meteo calls now use a five-second connect timeout and a 30-second
  read timeout. Four regression cases failed before the fix and passed after it.
  Earlier timeout/failure logs remain historical evidence, not the current result.
- Commit `1a9b2b7` separates deterministic application tests from two explicit
  Open-Meteo compatibility smoke checks. Ordinary pytest runs deselect live
  providers; Requests HTTP requires both the live marker and explicit opt-in.
  `make test-all` opts in and still runs the complete collected suite.
- With Python 3.14.7, uv 0.12.10, `UV_LOCKED=1` and
  `DJANGO_SETTINGS_MODULE=surfhub.settings.testing`, focused offline tests passed
  **40 tests**; `make check` passed lint/format and **546 tests, two deselected**.
  After explicit owner approval, **one** `make test-all` run passed **548 tests**
  in 14.28 seconds, including both real Open-Meteo requests. No retry-until-green
  or further live run was performed for documentation reconciliation.
- This verifies application behavior in isolated Django settings (SQLite,
  disabled migrations, eager/in-memory Celery) and the two provider contracts.
  It is not a new PostgreSQL, real-worker, container, CI or deployment result.
  The previously recorded service checks remain separate evidence.

### Later image checkpoint and evidence reuse

The later production build passed with image
`sha256:94aa26ffff43760a65179348cb0e18dce34d24ad9ed2c83c062e1555e26c9c0c`.
A disposable WSGI probe using its Gunicorn behind unchanged nginx verified valid
client chunks become Content-Length with no Transfer-Encoding, malformed chunks
receive nginx 400, and incomplete bodies receive no early application response.
TLS identity verification remained enabled. Containers/network were removed;
`framing-probe.log` records exit 0.

This is build/framing evidence, not a full Django/container rerun or proof of VPS
state. The broader runtime checks and native inventory belong to `fe04990…`.
Later testing/guidance changes in `1a9b2b7` and `33442c4` did not change production
application code, locked packages, Dockerfile, Compose or nginx configuration.
Existing boundary evidence is reused within those limits; no single image is
claimed to have passed every check at the final revision. The release build and
normal deployment gates remain required.

### Agreed security disposition

After discussing the concrete paths and the AVISO input source, the owner agreed
to finish this assessment without further package changes or speculative audits.
The owner remains responsible for release decisions and ordinary dependency
maintenance. Retain the current published Gunicorn/native packages and remaining
image components: no additional actionable external attack path was identified
in the bounded review. Known library defects are not declared fixed or harmless.

- Take suitable published Gunicorn fixes and corrected native wheels through
  normal dependency maintenance, with checks appropriate to the changed path.
  Do not fork/vendor Gunicorn, compile a custom HDF5 stack, or introduce an image
  redesign merely to eliminate scanner matches.
- Retain the inspected boundaries: nginx-only public ingress with request
  buffering, direct AVISO FES files rather than user-supplied datasets, no remote
  netCDF extraction and disabled PROJ networking. Reassess if these paths change
  or a relevant advisory establishes a reachable defect.
- Before production acceptance, the operator must confirm that effective VPS
  ingress matches Compose/nginx: Gunicorn has no direct public route and nginx
  buffering has not been disabled. Local tests do not establish this. No VPS
  access was performed or authorized for this documentation step.

The assessment follows the owner-approved
[security rules](../agent-rules/security.md#assessing-security-findings).
No scanner suppressions, blanket risk waiver or production acceptance are implied.

### Remaining closeout and deployment steps

- Review the final diff, obtain approval for publication/integration, and require
  passing PR CI on the eventual updated branch. Keep this active plan and its
  inbound references until integration; then move durable security rationale to
  the production decision before removing the completed plan.
- The owner handles release/deployment separately under the existing
  [deployment runbook](../production-deployment-guide.md), including required
  release tests, build, migrations and health/deploy checks. Confirm the ingress
  boundary above rather than treating this local assessment as VPS verification.
  No tag, workflow dispatch or deployment is authorized by this plan update.
- HTMX 1.9.12 retention is recorded in the web decision; the owner-requested
  [HTMX 2 plan](2026-10-02-htmx-2-upgrade.md) is committed but remains proposed.
  PR35/PR36 keep their existing plans; PR61 tide validation remains separate.
  The owner agreed not to expand this refresh into unrelated work.
- At the owner's request, the mypy baseline and all seven retained UI
  observations now have a separate
  [implementation plan](2026-10-02-known-issues-follow-up.md), with sources and
  explicit checks before fixing historical observations. Only the plan was
  added; no typing/UI fix or GitHub issue was created here. Prototype alert
  cleanup remains separate; no alerts were dismissed or prototype files removed.

## Completion Criteria

- [x] Ruff root/service/hook versions agree; locks are consistent.
- [x] PostgreSQL/Redis workflow images match Compose exactly.
- [x] nginx target is selected, pinned and verified with configuration/TLS smoke.
- [x] Application, PostgreSQL, worker, timezone and image checks passed at the
  recorded checkpoints; final provider results and image/revision limits are
  explicit, with no claim of one full-suite-tested final image.
- [x] Reviewed image/native findings and Gunicorn concerns have concrete fixes
  or an owner-agreed disposition; actual VPS ingress verification remains named
  as a production acceptance step.
- [x] HTMX retention has canonical documentation and its separate proposed
  upgrade plan; typing/UI observations have a separate follow-up plan rather
  than extending this refresh.
- [ ] Implementation is reviewed and, after approval, integrated; the active plan
  and obsolete references are removed. Future bot updates are normal maintenance.
