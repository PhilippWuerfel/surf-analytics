# Repository Dependency Refresh

**Date:** 2026-09-07
**Last reviewed:** 2026-09-09
**Status:** PR #43 merged; production runtime rollout completed; remaining update groups open
**Priority:** Dependency refresh before PR 35, then PR 36

## Goal And Working Agreement

Develop with current stable packages, not merely the minimum versions that fix
known vulnerabilities. Take straightforward updates in small, related groups.
Prioritize known applicable security fixes. Keep a supported older line when the
newer release requires disproportionate adaptation or introduces operational risk;
record the concrete reason instead of forcing a migration.

The owner clarified this approach on 2026-09-08. It replaces the previous long
sequence of mandatory phase gates. Follow [agent behavior](../agent-rules/agent-behavior.md):
minimal changes, no speculative infrastructure, and verification proportional to
the changed boundary. Small compatibility fixes are part of an update; substantial
refactoring, product changes or architecture changes require discussion first.

## Scope

- Root/service Python manifests and locks, including transitive and development
  packages; Python, uv, Ruff, mypy/stubs and pre-commit hooks.
- npm/Tailwind/PostCSS and downloaded Alpine, HTMX, Leaflet and Plotly assets.
- Docker images/OS packages, PostgreSQL, Redis, nginx and GitHub Actions.
- Updater coverage and documentation needed by these changes.

`prototypes/` is excluded. Do not update global workstation tooling incidentally.
Database/server major migrations, a new runtime-image architecture, deployment
redesign and recurring scanner/reporting infrastructure are not automatic
prerequisites. The owner has now approved the tested Python 3.14/PostgreSQL 18/
Redis 8 [platform targets](../decisions/production-platform.md) and their bounded
manual rollout. Do not confuse the repository target with verified VPS state.

## Current Checkpoint

- Planning/preparation PRs #38/#39 and the narrow deployment fixes #40/#41 are
  merged. Main before the refresh was `d46b1ac`; its application CI passed.
  Production workflow run `34245291710` succeeded for `v0.5.3-security02` at that
  commit. Neither the tag nor that run contains the package updates below.
- The owner approved publishing `chore/dependency-refresh-review` as one PR on
  2026-09-09. It includes documentation commits `ae8c002`/`36f7349` (also included in
  PR #42), later plan edits and all nine tested implementation files. The
  transferred implementation is byte-identical to the tested security worktree.
  PRs #42/#43 are now merged; inspected main is `c4238e2`. Subsequent owner
  approval covers the runtime rollout below, not unrelated changes.
- `chore/deployment-script-installer` and the unchanged
  `chore/dependency-refresh-2-security` worktree under
  `data/dependency-refresh-2026-09-07/worktrees/security/` remain preserved.
  Further runtime experiments must use a separate branch based on this checkpoint.
- Dependabot's remote `dependabot` branch collision was removed with explicit
  approval. Its YAML covers uv, npm, Docker, Compose and Actions; no configuration
  defect was established. A successful subsequent update job remains unverified.
- PRs #35 and #36 remain open and paused; #36 conflicts with main. Their existing
  closeout plans remain the acceptance criteria when this refresh finishes.

### First Python Update Group

The initial Python group touched six files: root/service `pyproject.toml` and `uv.lock`,
`services/surfhub/Dockerfile`, and `.github/workflows/deploy-production.yml`.

- Both Python floors are >=3.12.14; Docker uses Python 3.12.14 Bookworm and
  uv 0.12.10 with verified image digests. Release-test installs are locked and
  runtime versions aligned; existing deployment controls remain unchanged.
- Exactly eight service versions changed: Django 5.2.17, click 8.5.0, idna 3.19,
  lxml 6.1.3, pytest 9.1.1, sqlparse 0.6.0, tornado 6.5.8 and urllib3 2.7.0.
  Django stays on 5.2 LTS. Root tool versions and other service packages are
  unchanged; no packages, application code or test adaptations were added.
- Verified locally: dev/test/prod builds; `make check` with 521 tests; 521 tests
  against PostgreSQL with real migrations and no migration drift; all 527 tests
  including live providers; 11 deployment regressions. Application coverage: 71%.
- The restored database migrated successfully. Real Redis/worker/Beat probes
  verified retry, countdown, result expiry and scheduled execution. Flower
  rejected anonymous HTTP and accepted disposable basic authentication.
- Seven browser routes at desktop/mobile widths passed before/after. Spot and
  settings screenshots, fresh login/logout, settings persistence/restoration,
  and lazy Insights/Log tabs were checked. This was a core smoke, not the full UI
  matrix, live weather refresh, paid-provider, SMTP or public TLS validation.

### One-Off Image Scan

The owner allowed a useful, bounded scanner check on 2026-09-08. Trivy 0.74.0 ran
against the saved local prod image, without Docker-socket or credential mounts,
global installation, a service or a CI change. Findings are not an exploitability
assessment and do not automatically require new architecture or tooling.

Concrete follow-up from this scan:

- Corrected base-image pip to current stable 26.2.1 and explicitly install the
  Debian-security PCRE2 package (verified 10.42-1+deb12u1). The follow-up scan
  reports none of the original six pip/five PCRE2 findings. All three image
  targets build; 521 fast tests, deploy checks and real Gunicorn health pass.
- Three additional pip-vendor SBOM findings were checked against upstream and
  installed files: msgpack uses the pure-Python fallback, not the affected native
  unpacker; only setuptools' `pkg_resources` subset is present, without the
  affected PackageIndex/sdist functions. No suppression or vendor-code patch.
- The report also contains high/critical entries without a fixed version listed
  for this Debian line, including inherited build packages and kernel headers.
  Check affected functionality, architecture and upstream/distribution status;
  do not call them all exploitable, dismiss them all, or suppress them merely
  to get a green scan. Prioritize credible exposed paths and available fixes.

The earlier queries covered all 98 locked registry package versions, npm and
vendored-library advisory metadata without findings. That did not include the
base-image pip or OS packages. A scan supplements those checks and functional
tests; it is not required before every update group or every local iteration.

### Infrastructure Checkpoint

nginx is pinned to stable 1.30.4 Alpine; PostgreSQL to 15.19 Alpine and Redis to
7.4.11 Alpine, with verified multi-platform digests. Development/production
Compose and both workflows now use the same PostgreSQL image; release CI no
longer selects PG16. The PostgreSQL/Redis digests already match the isolated
reference services, so no database restart, restore or major migration was needed.

Both Compose files validate without resolving env files. The final test image
passes 521 real-PostgreSQL tests/migrations with no drift and 11 deployment
regressions. Unchanged nginx configuration passes `nginx -t` and a real local
TLS/HTTP smoke against the new prod image: HTTPS health200, HTTP301 redirect,
and exactly one HSTS/nosniff header. Disposable test containers were removed.
This used a disposable certificate, not the VPS or production Flower backend.

### Web/Async And Lean-Image Checkpoint

23 further version updates plus required `tzlocal`/`pytailwindcss` transitives
are implemented without application changes. Coordinator verified source/image
hashes, the lock delta and OS inventory: `--no-install-recommends` removes 59
packages (220 to 161), including unused codec libraries, with no retained OS
version changes. All three targets build. Final-image lint/format, 527 tests
including providers, 521 PostgreSQL tests/migrations/no drift and 11 deployment
regressions pass. Real retry/countdown/result-expiry/Beat and Flower auth pass.
Local nginx TLS login/logout, authenticated settings/list/country form and
WhiteNoise CSS serving pass; temporary accounts/processes were removed.

Gunicorn 26.2.0 is PyPI-current, but newer GitHub releases fix chunked framing.
Their PyPI endpoints return 404. Under the existing buffering-nginx configuration,
client framing is decoded before proxying; this is not blanket DoS protection or
proof of VPS exposure. Continue local verification without a source fork; before
release, check for an index-published fix and confirm the real proxy-only boundary.
Scientific wheels' bundled native libraries remain a separate review limit.

## Latest-Stable Runtime Trial

The owner-approved trial on `chore/runtime-current-stable`, based on PR #43 at
`d78bfb3`, passed on Linux/amd64: conventional Python 3.14.7 / Debian 13 Trixie,
PostgreSQL 18.6 and Redis 8.10.1. Earlier pins are a comparison baseline, not proof
that newer runtimes need adaptation.

- Trial implementation changes: the candidate Docker Python image pin and
  root-lock PyYAML 6.0.2 to 6.0.3 for its Python 3.14 wheel. Service dependencies,
  application/test code and Python minimum-version declarations remain unchanged.
- Root tooling and service wheel installs/native imports, 128 focused tests and
  dev/test/prod image builds passed. No source-build workaround was needed.
- One full application run on Python 3.14 with real PostgreSQL 18 migrations:
  527 tests passed, including six live-provider tests; coverage 71%. Lint/format
  and 11 deployment regressions passed. Only fixture-affected checks were rerun.
- A fresh PG18 volume restore retained the expected 128/373/89 aggregate counts;
  migrations/no drift, real Redis/Celery retry/countdown/expiry, Beat, Flower HTTP
  authentication, and non-root Gunicorn health/WhiteNoise CSS checks passed.
- Copied credentials/schedules were disabled; task resources removed; backup and
  existing container identities unchanged. PR #43 remains untouched. Private
  evidence and fixture corrections live under `runtime-trial/` in the evidence root.

Necessary targeted package-version updates are allowed; application-code changes,
custom build paths or extra migration implementation still require discussion.
The owner subsequently approved a separate PR, independent pre-land review and
manual VPS preparation before tag deployment. Branch
`chore/runtime-python314-postgres18-redis8` aligns Compose/workflow pins to the
verified versions, preserving volume names and changing the PG18 mount path.
The operator confirmed successful production rollout on 2026-09-09: release
`v0.5.4-updatepg18redis8` deployed `cc8de34`, with
[CI and deployment passing](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34354168302).
The [completed rollout record](2026-09-09-runtime-rollout.md) retains the agreed
procedure using the existing backup script and ordinary Docker/Git commands.
The script now stops restoration on SQL errors. Security review limits remain.

## Remaining Update Groups

Decide exact versions from current upstream metadata and release notes when
starting each remaining group, not from an old inventory.

1. **Remaining image triage:** assess the still-open findings above and apply
   small justified fixes. The available pip/PCRE2 fixes and infrastructure pins
   are now implemented/tested locally. Do not silently migrate data volumes to
   another major or redesign deployment controls.
2. **Scientific/tide packages:** web/validation/logging and the coupled async
   group are now tested locally. Update scientific/tide packages separately so
   numerical changes and bundled native-library updates are visible.
3. **Developer tools:** Ruff is aligned at 0.16.6 (PR #46 merged). The Mypy 2.3.1 /
   Django-stubs 6.1.0 candidate has partial upstream support for Django 5.2.
   Typecheck remains failing: 274 → 275 errors (two new User-model diagnostics,
   one resolved). The owner accepts this in the tool-only update; application
   code and checker settings stay unchanged. Typing cleanup is separate work.
4. **Frontend:** align a supported Node toolchain, then npm build dependencies.
   Update downloaded libraries separately where major compatibility changes
   deserve focused checks. Keep URLs and reviewed checksums together.
5. **Automation versions:** update Actions separately; runtime candidates belong
   to the joint trial above. Verify actual Dependabot recovery and keep its manual
   coverage gaps explicit.

If a group becomes a migration/refactor rather than an update, stop and present
its concrete cost and the supported alternative. Optional major migrations must
not indefinitely delay the ordinary refresh or return to PRs #35/#36.

## Update And Verification Loop

1. Read relevant release notes/advisories and check compatibility constraints.
2. Update only the chosen manifests/pins and generate locks with the declared
   tooling. Review unexpected transitive changes; do not loosen bounds blindly.
3. Rebuild the affected local Docker environment and run the focused check first.
4. Run `make check` for the group and the additional checks its boundary needs.
5. Review the small diff and actual results, record remaining limits, then
   proceed to the next group. Stop on an unexplained regression.

| Changed boundary | Additional verification |
|---|---|
| Django/database adapter | Real PostgreSQL migrations/tests and a core authenticated flow |
| Celery/Redis/Beat/Flower | A real broker/worker task; scheduler or HTTP checks where affected |
| Scientific/tide packages | Relevant tests and a representative fixed-input tide calculation; real FES extraction when affected |
| npm/browser libraries | Asset/hash build and affected desktop/mobile interactions |
| Runtime/base images/nginx | Production build and service/HTTP smoke; TLS/config checks for nginx |
| Stateful major version | Separate approval and an actual restore/rollback rehearsal |

Run `make test-all` at provider/scientific checkpoints and before release.
Reuse valid baseline evidence; do not repeat the entire browser or deployment
rehearsal for every package. Expand checks when a change or observed failure
justifies it. Keep mandatory tests/hashes and security assertions intact.

Known applicable vulnerabilities with available fixes must be addressed; review
unfixed or disputed findings against actual exposure and document the decision.
A failed advisory lookup is missing evidence, not a clean result. Use additional
tools only when they answer a concrete question with proportionate effort; no
new recurring automation by default.

## Local Data, Evidence And Existing Limits

Use `data/db/db_2026-09-06_030001.sql.gz` only to restore isolated local data, never
overwrite the backup or an existing development/production volume. Disable copied
logins/sessions and outbound schedules; use disposable credentials and controlled
jobs. The current copy retains 128 spots, 373 sessions and 89 checks.

Evidence and detailed old measurements are private under
`data/dependency-refresh-2026-09-07/`, particularly `phase-2/checkpoint.md` and
`phase-2/trivy/`. Browser artifacts/credentials are under `.playwright-cli/`.
Do not commit dumps, credentials, raw account data or private screenshots.

Keep these pre-existing issues separate from dependency regressions:

- mypy has a failing baseline and mismatched Django stubs; it is not a new gate.
- The service-only Docker test layout needs a full repository mount for now.
- PR #35 button context and PR #36 midnight/DST chart issues remain open.
- Imperial tide labels lack value conversion; a manual-session duration display
  issue and favicon 404 were observed. Do not silently fix them in package diffs.
- Current local HTTP/broker tests do not establish VPS state or public TLS health.

## Review, Release And Completion

Keep update groups reviewable and separate from unrelated work. Preserve the
existing branches and unpublished documentation. Do not commit, push, merge,
tag or deploy without the applicable owner approval.

Before release, review the tested revision, current relevant security findings,
remaining operational risks and recovery under the existing
[deployment guide](../production-deployment-guide.md) and
[backup runbook](../../scripts/BACKUP.md). Local update approval is not deployment
approval. A Git revert does not reverse database writes or migrations.

Done means the maintained surfaces have reviewed current versions or a concrete
supported-retention reason, relevant checks pass, known applicable security
findings have a reviewed disposition, and documentation matches the result.
Resume PR #35, then #36; remove this plan when its work is complete, following the
[plan lifecycle](README.md#lifecycle).
