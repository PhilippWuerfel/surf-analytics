# Repository Dependency Refresh

**Date:** 2026-09-07
**Status:** Active; Phase 1 merged; Phase 2 scope is next for owner approval
**Priority:** Execute before PR 35 and PR 36; PR 36 still follows PR 35.
**Current checkpoint:** `main` at `d46b1ac`, verified against GitHub on 2026-09-08.
**Original measurement baseline:** `211c63f` on 2026-09-07.

## Outcome

Bring every maintained dependency surface outside `prototypes/` onto a reviewed,
supported release, remove known remediable vulnerabilities, and make subsequent
updates routine. Prove compatibility against the restored realistic database,
automated tests, browser behavior, background work, and production-shaped local
containers before deploying. Preserve the one-VPS Django/Compose architecture
and existing product contracts.

This document proposes the execution workflow. Creating it does not authorize
commits, pushes, merges, releases, production changes, or all later phases. Stop
after each phase's evidence review until the owner authorizes the next phase.

## Current Progress — 2026-09-08

- Planning PR [#38](https://github.com/PhilippWuerfel/surf-analytics/pull/38)
  and preparation PR [#39](https://github.com/PhilippWuerfel/surf-analytics/pull/39)
  are merged. Phase 1's non-deploying PR CI, PostgreSQL migration suite,
  application-only coverage, HTTP/broker test isolation, pinned Actions and
  version-pinned uv with locked Docker installs are implemented. Main
  [run 34236511859](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34236511859)
  passed all three jobs at `d46b1ac`: fast checks, PostgreSQL checks and prod build.
- The bounded deployment corrections are merged in
  [#40](https://github.com/PhilippWuerfel/surf-analytics/pull/40) (SSH host
  verification, input/token handling and existing Action pins) and
  [#41](https://github.com/PhilippWuerfel/surf-analytics/pull/41) (exact existing
  container/HTTP health gates). These do not implement the broader release,
  migration-order, all-role health or recovery proposals below.
- Production workflow
  [run 34245291710](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34245291710)
  succeeded for `v0.5.3-security02` at `d46b1ac`, including its test and deployment
  jobs. This is runner evidence, not an independent current VPS inventory or
  proof that installed protected scripts match the repository.
- Phase 2 has **not** started: root/service Python and npm lockfiles are unchanged
  from the original baseline. The release tag above is not a package-security
  refresh. CI uses Python 3.12.14, while the Dockerfile still uses 3.12.3.
- The remote `dependabot` branch collision was reconfirmed in
  [run 34215514684](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34215514684).
  After owner approval, the branch was deleted with an exact-SHA lease on
  2026-09-08; it had no unique commits against main and no open PR. Remote absence
  was verified. Successful subsequent updater jobs remain unverified; deleting
  the blocker is not evidence that update PR creation now succeeds.
- PR 35 and PR 36 remain open and paused. PR 36 currently conflicts with main;
  reconcile it only at its existing closeout checkpoint, after PR 35.

Historical measurements below remain dated evidence, not current runtime or
security claims. Unfinished Phase 0 inventory/reference gaps and phase-specific
checks still apply. Phase 1's merge does not authorize later upgrades or rollout.

## Scope And Sources Of Truth

- Root and service `pyproject.toml` and `uv.lock`, including transitive, optional
  test, development, build-system, and platform-specific dependencies.
- Dockerfile stages, OS packages, Python, uv, Node/npm, both Compose files,
  PostgreSQL, Redis, nginx, GitHub Actions, and updater configuration.
- npm manifest/lock, Tailwind/PostCSS, and separately downloaded Alpine, HTMX,
  Leaflet, Plotly, CSS, image assets, and their checksum manifest.
- `.pre-commit-config.yaml`, root/service Ruff and mypy alignment, Makefile,
  setup documentation, backup/restore scripts, and deployment scripts.
- Project-local tool versions and a read-only VPS Docker/Compose/OS inventory.
  Host upgrades require an explicit maintenance step; do not update the whole
  development workstation or install a replacement platform incidentally.
- `prototypes/` and its lockfile are excluded from updates, formatting, and
  migration work. Existing unrelated PR fixes remain separate.

Stable behavior remains owned by [specifications](../specs/README.md), current
boundaries by [architecture](../architecture.md), and operational procedures by
the [deployment guide](../production-deployment-guide.md) and
[backup runbook](../../scripts/BACKUP.md). PostgreSQL 15 is explicitly named in
the accepted [platform decision](../decisions/production-platform.md); phase 7
requires an approved decision update before changing that boundary.

## Measured Baseline

Private working evidence is under `data/dependency-refresh-2026-09-07/`, which is
gitignored. Do not commit database dumps, raw runner logs, account data, browser
storage, screenshots containing private records, or credentials. This plan
contains the shareable findings needed to resume on another machine.

### GitHub And The Supplied Report — Original 2026-09-07 Baseline

The findings in this subsection describe the pre-preparation baseline. Use the
current progress checkpoint above for merged corrections and later runs.

The report `data/2026-09-07-ci-cd-deployment-status-report.md` is useful input,
not an authoritative specification. Its runner evidence was independently read:

- The latest production workflow run at that measurement was
  [34108616103](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34108616103),
  successful on tag `v0.5.2-hardening`, SHA
  `c8520901323e830c3bf4fb8ba66048876c91aaf8`. Both job metadata and the full
  3,761-line runner output were accessible. Current `main` has later merges and
  documentation changes; do not describe the deployed tag as current `main`.
- Runner tests: 521 passed, six deselected, 78 warnings, reported coverage 83%.
  Python was 3.12.14 in the test job and 3.12.3 in the Docker build. uv setup
  installed 0.12.10. Post-deploy migration/setup/health/security steps succeeded.
- Confirmed in code: no PR-triggered CI, manual dispatch can reach deployment,
  disabled SSH host verification, CI PostgreSQL 16 versus Compose PostgreSQL 15,
  development settings forced for CI tests, and an unqualified `pg_isready`.
  The reported `root` role errors and static-directory warnings are present.
- Confirmed in scripts: `healthy|running` is a substring check (including the
  `healthy` substring in `unhealthy`); service startup precedes migrations; web
  health does not establish worker, Beat, broker, or public TLS readiness.
- Confirmed locally: the prod stage inherits compiler tooling. Tests and
  generated/test-support code contaminate the reported `--cov=.` baseline.
  Expected constraint failures, scanner 404s, and noninteractive apt messages
  are not themselves application regressions.
- [Dependabot run 34110259120](https://github.com/PhilippWuerfel/surf-analytics/actions/runs/34110259120)
  failed because remote branch `dependabot` prevented creation of
  `dependabot/...` refs. It had no commits unique against the measured main.
  The approved branch deletion and remaining validation are recorded in the
  current progress checkpoint above.
- GitHub reports no environments. Rulesets and main protection queries return
  HTTP 403 with a private-repository plan restriction. Do not assume environment
  approvals or enforced branch rules are available. Repository-side checks and
  explicit operator approval are required; a GitHub plan change is a separate
  choice, not a hidden prerequisite.
- The report's broad version recommendations are consistent with the upstream
  sources checked below. Its inventory omits many Python dependencies, npm and
  vendored browser libraries, broken Dependabot, and the failing type baseline.
  An old version number alone is not proof of exploitability or end of support.
- Exact live VPS image digests, OS state, Docker/Compose versions, and currently
  running PostgreSQL/Redis/nginx patches remain unmeasured. The backup identifies
  PostgreSQL/pg_dump 15.17 on September 6; that does not prove today's VPS patch.

### Local Environment And Verification — Original 2026-09-07 Baseline

| Check | Measured result | Evidence file |
|---|---|---|
| `make check` | Pass: Ruff, 88 formatted files, 521 tests; six integration tests excluded | `make-check.log` |
| `make test-all` | Pass: 527 tests including six live Open-Meteo tests | `make-test-all.log` |
| `make typecheck` | Fail: 276 errors in 13 files, 126 files checked | `make-typecheck.log` |
| `make assets` | Pass: pinned vendor hashes and clean npm/CSS build; Node 26 emits `DEP0205` | `make-assets.log` |
| `npm audit --json` | Zero reported vulnerabilities in the npm dependency tree | `npm-audit.json` |
| Python version-specific PyPI advisory queries | 98 unique locked package versions queried without request errors; eight packages have advisory entries | `python-audit.json` |
| `docker build --target prod -t surfhub:upgrade-baseline services/surfhub` | Pass, including collectstatic; build uses available cache | `docker-build.log` |
| Docker test target build | Pass | `docker-test-build.log` |
| Test target's default `/app` layout | Fail at collection: `test_settings.py` assumes repository parents absent from the service-only image | `docker-tests.log` |
| Same Python 3.12.3 test image with full read-only repository mount | Pass: 521 tests, six deselected | `docker-repository-tests.log` |
| npm advisory bulk query for four downloaded library versions | No reported entries; does not inspect bundled transitive code | `vendor-audit.json` |
| Backup integrity and restore | gzip validation and `psql -X -v ON_ERROR_STOP=1` restore pass | `restore.log` |
| Restored database migrations | Pass; no migrations to apply | `migrate.log` |
| Isolated reference `/health/` | HTTP 200 | Local HTTP observation |
| Playwright CLI browser sweep | 17 routes at 1440×1000 and 390×844; all 34 HTTP 200, no page errors, first-party HTTP errors or document overflow during the sweep | `browser/route-sweep.json` |

Host tests use Python 3.14.7, while the application container uses 3.12.3.
The host has uv 0.12.9, Node 26.8.1, npm 11.19.0, Docker Engine 29.7.2 and
Compose 5.5.0. Local database and Redis report 15.19 and 7.4.11. The built prod
image reports uv 0.12.10, Debian 12, non-root user `app`, and approximately
754 MB in Docker's image-size field. `gcc` remains installed. These measurements
are local, not VPS inventory, and are not a no-cache reconstruction guarantee.

The type baseline includes ORM/settings typing and a mismatched django-stubs
6.0.1 against Django 5.2.12. Only the Pydantic mypy plugin is configured. Fixing
the typing configuration may remove noise, but is not evidence that all 276
errors are false positives. Do not hide failures with blanket ignores or make
this failing command a required gate without first repairing its baseline.

### Database And Browser Reference

Source: `data/db/db_2026-09-06_030001.sql.gz`. It was restored into a new local
database, `surfhub_upgrade_baseline`, without replacing the existing development
database. The restored data has 128 spots, 373 sessions, 89 checks, 858,923
weather records, 234,461 tide predictions, and 128 constituent records. The
owner-designated reference account owns 330 sessions and 78 checks.

Container `surfhub-upgrade-baseline` serves the current application at
`http://localhost:8001`, bound to loopback. It shares the existing local Docker
network and source mount but uses the separate database, an in-memory broker
and result backend, no worker/Beat, and an in-memory email backend. No production
API credentials were supplied. Only the copied account was assigned the local
alias `baseline@example.test` and a disposable password; copied Django sessions
were cleared. Credentials belong under `.playwright-cli/` with restricted mode.

After explicit owner approval, `@playwright/cli` 0.1.19 was installed globally
for the active Node installation. The CLI uses existing `/usr/bin/chromium`
through `.playwright-cli/upgrade-config.json`; the project browser skill was not
overwritten by the CLI's suggested upstream skill installer. Two isolated named
browser sessions were used, without production credentials.

The completed route sweep covers home, spots, map, plan, spot forecast, session
list/detail, check list/detail, settings, spot/session/check creation forms,
CSV upload, about, imprint and privacy. Desktop and mobile screenshots and
machine-readable HTTP/error/width observations are in `browser/`. Signup,
password-reset and resend-verification forms were also inspected. This is a
viewport-based Chromium reference, not a cross-browser or real-device audit.
The `/spot-checks/` route is intentionally an HTMX row fragment, not a standalone
styled page; its direct-navigation screenshot is endpoint evidence. Its normal
container is the session list. There are 49 screenshots and two contact sheets.

Additional observed interactions:

- Anonymous home redirects to login; local reference credentials authenticate;
  account-menu logout works and a subsequent protected request redirects again.
- Spot search reduces the list to one matching spot. Map search, zoom and a
  marker popup work; Leaflet tiles load.
- Forecast day selection, lazy Insights and Log tabs work. Ten Plotly charts
  render on the populated spot, including polar/scatter/bar views, with no
  JavaScript errors; desktop and mobile screenshots were inspected.
- An existing preference form opens and saves. Metric → imperial plus knots
  persists, and original metric/default-wind settings were restored.
- A disposable check saves, converts to a session, and the original check is
  removed. The session's title, duration and notes are editable; the deletion
  modal cancels and subsequently deletes successfully.
- A synthetic Garmin CSV imports with a warning for an invalid `1:35` duration;
  this warning does not reject the entire row. Reimport skips the duplicate;
  correcting the duration to `01:35:00` with update mode updates that session.
- Disposable records were removed; the reference account again has 330 sessions
  and 78 checks. Final sweep screenshots use that cleaned reference state.

**Pre-existing findings, not upgrade regressions:**

1. `/favicon.ico` returns 404 on initial browser startup. No other first-party
   resource errors or page errors occurred in the measured route sweep.
2. The spot shows the incomplete/stale-forecast notice while rendering available
   weather and tide records. The isolated memory broker deliberately does not
   execute the announced refresh; this does not validate a live refresh worker.
3. PR 35's include-context problem is visible: Cancel/Delete controls can share
   the modal title as their accessible name; conversion/save controls can inherit
   the page title. Visual controls still respond to the recorded interactions.
4. Tide values keep their numeric meter values when the label changes to feet
   (e.g. `0.85m` becomes `0.85ft` at the same extreme). Temperature and wind do
   convert. `forecast.py` passes tide arrays through without a display-unit
   conversion, while `conditions-viz.js` appends the chosen sea-level unit. Record
   this separate product-correctness defect; do not silently fold its fix into
   dependency updates or treat current imperial tide screenshots as correct.
5. A disposable manual session's detail showed `N/A` for duration although its
   edit form retained `00:30:00`. Preserve this observation for focused follow-up;
   the cause was not established by this planning task.

**Limits:** no signup activation/reset token completion, SMTP delivery, Sentry
delivery, paid StormGlass request, live worker/Beat refresh, new spot save/delete,
bulk deletion, exhaustive validation/authorization, or midnight/DST boundary
exercise was performed in this browser run. Chart hover/drag and keyboard/touch
coverage are not exhaustive. These are explicit phase-specific regression and
runtime checks below, not claimed successes. The following matrix defines the
desired execution-workflow coverage in addition to the measured baseline.

| Flow | Required reference and post-update exercise |
|---|---|
| Accounts | Anonymous redirect, login, settings, unit/wind-unit change and restoration, password forms, logout; signup/reset against local email capture |
| Home and plan | Populated dashboard, favorites, date/spot filters, empty/stale condition states; no claim of implemented ranked recommendations |
| Spot list/map | Search/filter, Leaflet tiles/markers/popups, detail navigation, desktop/mobile layout |
| Spot detail | Forecast day changes, lazy Insights and Log tabs, chart hover/selection, map, notes, favorites, preference editing and save |
| Sessions | List/filter/pagination, tracked and manual detail, local/UTC labels, create/edit/delete disposable session, overlap validation |
| Spot checks | List/detail, create/edit disposable check, cancel conversion then successful conversion; deletion only after session save |
| Import | Small synthetic Garmin CSV: import, duplicate, update mode and invalid file; preserve historical reference data |
| Charts | SVG condition charts and Plotly Insights separately; polar/bar/scatter, cursor, selected intervals, late-night and DST references |
| Responsive/accessibility | At least 1440×1000 and 390×844; keyboard navigation, focus, modal open/cancel, horizontal overflow and clipped controls |
| Failures | Browser console/network, first-party 4xx/5xx, missing static assets, worker/backend errors; distinguish third-party tile/provider failures |

Use `playwright-cli` and the [browser skill](../../.agents/skills/playwright-cli/SKILL.md),
current snapshots and actual element references. Save screenshots under
`data/dependency-refresh-2026-09-07/browser/` as requested by the owner; keep
authentication state under `.playwright-cli/`. Record route, viewport, action,
expected/observed result, filename, and limitations in a local manifest. Inspect
the images, not only their existence. Use disposable records for mutation tests.
Preserve date/spot/viewport references for before/after comparison; live forecasts
and a clock advancing beyond the backup's forecast horizon are not pixel-stable.

Known PR 35 button-context and PR 36 midnight/DST issues remain baseline defects.
Record them rather than silently folding those product changes into upgrades.
If one prevents a required check, propose the smallest separate prerequisite and
obtain agreement before changing the priority/order.

## Version And Security Decisions

Versions below were queried on 2026-09-07 and are **candidates**, not a claim
that the combined environment has been solved or tested. Re-query each phase
before locking, reject prereleases/yanked artifacts, inspect release notes,
verify available image tags/architecture/digests and wheels, then record the
exact accepted result. Use supported stable/LTS releases; retaining a supported
line requires a reason and a revisit date, not merely an old pin.

### Runtime, Infrastructure And Tooling

| Surface | Baseline | Proposed target and rationale |
|---|---|---|
| Python | Docker 3.12.3; CI 3.12; host 3.14.7 | Security step 3.12.14, then 3.14.7 after scientific wheels and worker validation; no 3.15 prerelease |
| Django | 5.2.12 | 5.2.17 LTS; support through April 2028. Defer 6.1.1 unless a specific product gain outweighs shorter support and migration cost |
| uv | `latest` image; local host 0.12.9; CI/container 0.12.10 | Pin 0.12.10 and reviewed image digest; align local/CI/build, frozen/locked installs |
| Node/npm | `node:22-slim`; host 26.8.1/11.19.0 | Node 24.20.0 LTS with npm 11.19.0; project-local tool selection, same image in CSS build and CI |
| PostgreSQL | Compose 15; local 15.19; CI 16 | First align/pin 15.19, then separately migrate to 18.6; 15 remains supported until November 2027 if migration is explicitly deferred |
| Redis server | `7-alpine`; local 7.4.11 | Pin 7.4.11 first; controlled 8.10.1 candidate after client/queue and persistence rehearsal, plus license review |
| nginx | `1.27-alpine` | Stable 1.30.4; security-priority branch update, tested separately from DB migration |
| Base OS/build packages | Python slim Debian 12; mutable Node/Alpine tags; apt build tools inherited | Select supported explicit distro variants plus digests, rebuild and scan; fresh runtime stage without compilers/headers |
| GitHub Actions | checkout v5, setup-python v5, setup-uv v5 | Verified latest v7.0.1, v7.0.0, v10.0.1; review migration notes and pin complete commit SHAs |
| Ruff | root/service/hook 0.15.4 | 0.16.6 consistently across all three; separate mechanical changes from behavior changes |
| mypy | root 1.17.0, service 1.19.1 | Evaluate 2.3.1 after fixing configuration and matching Django stubs; inspect changed diagnostics individually |
| django-stubs | 6.0.1 | Compatible 5.2.9 candidate while Django stays 5.2; latest 6.1.0 is not automatically the right target |
| pre-commit / hooks | 4.2.0 / v6.0.0 | pre-commit 4.6.2; hooks v6.0.0 already current; refresh isolated hook dependencies and keep prototype exclusion |
| Docker/Compose host | Local 29.7.2 / 5.5.0; VPS unknown | Inventory VPS first, choose supported host packages and maintenance/reboot window if needed; project functionality does not require host version churn |

Sources: [Python releases](https://www.python.org/downloads/),
[Django support](https://www.djangoproject.com/download/),
[Django/Python compatibility](https://docs.djangoproject.com/en/5.2/faq/install/),
[PostgreSQL policy](https://www.postgresql.org/support/versioning/),
[Node lifecycle](https://nodejs.org/en/about/previous-releases),
[Node release metadata](https://nodejs.org/dist/index.json),
[nginx releases](https://nginx.org/en/download.html),
[Redis release](https://github.com/redis/redis/releases/tag/8.10.1),
[Redis security policy](https://github.com/redis/redis/blob/unstable/SECURITY.md),
[uv](https://github.com/astral-sh/uv/releases/tag/0.12.10),
[checkout](https://github.com/actions/checkout/releases/tag/v7.0.1),
[setup-python](https://github.com/actions/setup-python/releases/tag/v7.0.0),
[setup-uv](https://github.com/astral-sh/setup-uv/releases/tag/v10.0.1).

### Application Python Dependencies

The complete root/service lock inventory and latest PyPI metadata are in
`python-inventory.json`. Include every transitive dependency in the lock diff
and security review, even when it is absent from this direct-dependency table.

| Package/group | Locked → candidate | Verification focus |
|---|---|---|
| Celery | 5.4.0 → 5.6.3 | Real Redis tasks, retries/countdown, result expiry, worker shutdown/restart |
| Redis Python client | 5.2.1 → newest Celery/Kombu-compatible stable (latest 8.1.0) | Solver constraints and runtime API behavior; server and client versions are separate choices |
| django-celery-beat / Flower | 2.8.1 / 2.0.1 → 2.9.0 / 2.1.0 | Scheduler migrations, exactly one Beat, schedule persistence, task visibility |
| Gunicorn | 23.0.0 → 26.2.0 | WSGI startup, proxy headers, timeout/shutdown, request handling |
| WhiteNoise / django-tailwind | 6.9.0 / 4.2.0 → 6.12.0 / 4.5.0 | Static manifests/compression/cache and CSS build integration |
| python-json-logger | 3.3.0 → 4.2.0 | JSON structure, logging config, redaction and error-reporting tests |
| django-countries | 7.6.1 → 9.0.0 | Country form choices, saved codes, labels and map/filter behavior |
| requests / psycopg2-binary | 2.33.1 / 2.9.10 → 2.34.2 / 2.9.12 | Provider timeouts/parsing, PostgreSQL connection/TLS and migrations |
| Pydantic | 2.12.5 → 2.13.5 | Validation/coercion and service structures; aligned pydantic-core |
| pyTMD / SciPy | 3.0.4 / 1.17.1 → 3.0.9 / 1.18.1 | Real FES extraction and tide prediction, time/units, numeric error and memory |
| timezonefinder | 8.2.1 → 8.3.0 | Coordinate-to-timezone lookups, NumPy/native dependencies and DST |
| h5py / netCDF4 | 3.16.0 / 1.7.4 already current | Recheck wheels and bundled HDF5/netCDF native-library security |
| astral / sentry-sdk | 3.2 / 2.68.1 already current | Sun boundaries; Sentry remains optional with privacy-safe configuration |
| pytest / pytest-django / pytest-cov | 8.4.1 / 4.11.1 / 6.2.1 → 9.1.1 / 4.14.0 / 7.1.0 | Advisory remediation, collection/fixtures, settings, coverage behavior |
| debugpy / django-browser-reload | 1.8.16 / 1.18.0 → 1.8.21 / 1.21.0 | Dev-only installation, reload/debug workflows; absent from prod |
| hatchling and build requirements | Unbounded build backend declaration | Record actual build isolation inputs; keep builds reproducible without adding unused packaging machinery |

Several `~=` constraints currently prevent these updates (Celery, Redis client,
Beat, Flower, WhiteNoise and JSON logger). A blanket `uv lock --upgrade` cannot
fulfil the plan. Review direct constraints intentionally and update the coupled
lock entries together. Do not loosen every bound to solve an unexplained conflict.
PyPI package JSON provides candidate versions and dependency metadata, e.g.
[Celery 5.6.3](https://pypi.org/pypi/celery/5.6.3/json) and
[SciPy 1.18.1](https://pypi.org/pypi/scipy/1.18.1/json).

### Frontend Build And Downloaded Libraries

| Surface | Locked/downloaded → candidate | Decision |
|---|---|---|
| Tailwind / @tailwindcss/postcss | 4.2.2 → 4.3.3 | Update together; screenshot form/layout/chart comparisons |
| PostCSS | 8.5.27 → 8.5.28 | Patch with build checks |
| postcss-cli / postcss-nested | 11.0.1 / 7.0.2 → 12.0.0 / 8.0.1 | Node 24 first; new releases require newer Node |
| cross-env | 7.0.3 → 10.1.0 | Node >=20 required; validate dev watch and production commands |
| forms / simple-vars / rimraf | Candidates 0.5.11 / 7.0.1 / 6.1.3 | Check actual lock and transitive resolution; retain already-current entries |
| Alpine | 3.14.9 → 3.17.1 | Dropdowns/modals and lifecycle after HTMX swaps |
| HTMX | 1.9.10 → 2.0.10 | Separate browser migration checkpoint; CSRF, request defaults, swap scripts/events, lazy tabs |
| Leaflet | 1.9.4 → 1.9.4 | Already latest stable; keep matching CSS/icons and hashes; no prerelease migration |
| Plotly | 2.35.2 → 4.0.0 | Review both 3.x and 4.x breaking changes; validate Insights independently of SVG condition charts |

Candidate metadata: [npm registry](https://registry.npmjs.org/), with captured
per-package results in `npm-versions.json` and `npm-outdated.json`.
Review the [HTMX migration guide](https://htmx.org/migration-guide-htmx-1/) and
[Plotly 4 release notes](https://github.com/plotly/plotly.js/releases/tag/v4.0.0).
The application's Plotly charts use bar, scatter and polar traces; absence of
Mapbox traces does not prove all 3.x/4.x changes are irrelevant. Check color,
layout, interaction, and resize semantics too. Downloaded libraries are outside
`npm audit` and ordinary npm Dependabot coverage. Update URLs and reviewed
`vendor.sha256` together; never remove checksum verification to make a build pass.

### Security Findings And Acceptance Policy

Version-specific PyPI responses identify the following affected locked packages.
Aliases such as PYSEC/GHSA can describe the same vulnerability; do not add their
counts together or equate a version match with demonstrated exploitability.

| Package | Locked | Reported fixed releases | Candidate rechecked 2026-09-08 |
|---|---|---|---|
| Django | 5.2.12 | Multiple fixes through 5.2.17; stay on 5.2 LTS | 5.2.17 |
| click | 8.2.1 | >=8.3.3 | 8.5.0 |
| idna | 3.10 | >=3.15 | 3.19 |
| lxml | 6.0.2 | >=6.1.0 | 6.1.3 |
| pytest | 8.4.1 | >=9.0.3; test/development exposure | 9.1.1 |
| sqlparse | 0.5.5 | >=0.6.0 | 0.6.0 |
| tornado | 6.5.5 | Multiple fixes through 6.5.8; Flower path | 6.5.8 |
| urllib3 | 2.6.3 | >=2.7.0 | 2.7.0 |

The rechecked candidates have non-yanked artifacts and no non-withdrawn advisory
entries in their version-specific PyPI responses. This verifies metadata only:
release notes, solver compatibility, native libraries and runtime tests remain
unchecked. These are not accepted pins or a complete security audit.

Primary package evidence is reproducible via
`https://pypi.org/pypi/<package>/<locked-version>/json`, including advisory links,
aliases, details, withdrawal status and `fixed_in`; the complete responses are
in the local audit artifact. Inspect individual advisories and current fixes
before execution. nginx 1.27 is also below numerous fixed upstream ranges;
assess configured modules without postponing its supported stable update.
See [nginx security advisories](https://nginx.org/en/security_advisories.html).

The current npm result does not cover OS packages, native wheel libraries,
vendored JS, actions, host software, or undisclosed vulnerabilities. No image/OS
scanner was installed or run in this planning baseline. Dependency phases select
pinned local image/Python audit tools, using the preserved audit draft as input;
do not call this repository vulnerability-free based on the present queries.

Release gate: no known applicable critical/high vulnerability with an available
fix, and no unreviewed lower-severity findings. For unfixed or disputed findings,
record advisory, affected artifact, exposure, mitigation, owner, expiry/recheck
date and explicit acceptance. Retained supported older major versions require
the same visible rationale. Scanner/database download failures are failures to
measure, never a clean report.

## Execution And Review Strategy

Each implementation phase gets its own branch and PR, with one reviewable
checkpoint per phase and small commits for coupled changes inside it. Each PR
must be independently reviewable and deployable after its stated prerequisites;
do not bundle subsequent phases into it. Discuss an additional split if a phase
becomes too large. Pause and agree how to continue if implementation context
becomes too large to manage reliably.

Start each implementation branch from freshly fetched, clean `origin/main`
after the preceding approved PR has landed. Suggested prefix:
`chore/dependency-refresh-<phase>-<topic>`. Planning, preparation and the bounded
deployment PRs have landed; no stacked draft prerequisite remains. Preserve
recent descriptive commit style and keep documentation-only cleanup separate
from the next package implementation.
Use merge commits for these phase PRs so tested checkpoints remain visible;
do not rebase or force-push published branches without permission.

Before asking for a phase review, supply the exact version/constraint/lock diff,
focused and aggregate results, browser evidence, vulnerabilities, open failures,
rollback procedure, and proposed next step. The owner approves that concrete
result, commit/push/merge and the next phase explicitly. Approval of one phase
does not approve deployment. Stop on a reproducible new regression; isolate or
revert the current candidate locally and retain its failure evidence.

### Phase 0 — Finish Reference And Approve Decisions

1. Review the recorded browser baseline and known defects. Fill the specific
   coverage gaps needed for the next phase and preserve comparable screenshots.
2. Preserve the completed Python 3.12.3 test result with a full repository
   layout; retain the default Docker test target's collection failure as a
   known baseline issue. The successful invocation was:
   `docker run --rm -v "$PWD:/workspace:ro" -w /workspace/services/surfhub surfhub:upgrade-baseline-test /app/.venv-docker/bin/python -m pytest -m 'not integration' -p no:cacheprovider`.
3. Inventory live VPS versions/digests, distro support, disk/RAM, backups and
   restore duration using narrowly scoped read-only commands. Never print env
   files or all `docker inspect` fields. Record exact image identity as well as
   `python --version`, `uv --version`, `postgres --version`, `redis-server
   --version`, `nginx -v`, `docker version`, `docker compose version`.
4. Approve the target policies: Django LTS, Python 3.14 after compatibility,
   Node 24 LTS, PostgreSQL 18 separate migration, Redis 8 only after queue tests;
   agree temporary typing treatment and maintenance/rollback constraints.

**Gate:** reference and its documented limits reviewed by owner; no unknown setup
failure presented as success; plan approved. No version changes yet.

### Phase 1 — Minimal Local Validation Preparation

**Status:** Implemented and merged in PR #39; subsequent main CI passed at
`d46b1ac`. The scope below records this completed prerequisite, not pending work.

1. Add non-deploying PR CI, explicit test settings, and a separate real
   PostgreSQL migration/constraint job aligned with production major 15. Fast
   SQLite/eager-Celery tests and PostgreSQL/Redis runtime coverage have different
   purposes. Fix qualified PostgreSQL healthcheck and product-only coverage.
2. Pin uv and the new PR Actions, use locked installs, and keep the production
   deployment workflow/scripts and production Compose behavior unchanged.
3. Isolate UI/unit tests from live HTTP and Redis; retain explicit networked
   integration tests. Confirm the same suite with the CI Python and PostgreSQL
   locally. Use the local Docker environment for iteration, then CI to confirm
   a tested checkpoint rather than as the primary debugging loop.
4. Correct application coverage and retain the known mypy baseline separately.
   Add Actions to Dependabot's existing configuration. Extensive scheduled
   reporting and new release machinery are not prerequisites for local updates.

**Gate:** local checks, PostgreSQL migrations/tests and production build pass;
PR CI confirms that checkpoint without access to deployment secrets. Owner
reviews the preparation PR before Phase 2 starts. No release/deployment behavior
changes in this PR. Further implementation is visible in the main conversation;
background sessions require an agreed, working monitoring surface first.

### Separate Work Package — Deployment Safety Review

**Status:** Narrow corrections merged as PRs #40/#41; the later deployment
workflow succeeded as recorded above. Do not reopen those PRs or describe them
as pending drafts. Broader deployment proposals were not implemented by them.
Before approving further changes, inspect the actual VPS configuration,
protected-script ownership, sudo boundary, Compose version, backups and recovery.

Review each proposed correction independently: immutable tested tag/SHA/main
identity, authenticated SSH host keys, concurrency, migration/start ordering and
exact internal/public health. Prefer the smallest correction justified by a
confirmed failure. Changes to script arguments and protected installation require
a documented compatibility and recovery procedure. Local fixtures, real local
Compose rehearsals and negative tests support review but do not prove VPS safety.
Keep rollout approval and protected-script installation separate from PR review.

The additional audit/reporting workflow draft is also deferred. Run vulnerability
checks locally during each dependency phase and retain the evidence; select
isolated pinned audit tools without adding them to runtime dependencies. Decide
on recurring vendor/hook checks, grouping and reporting automation separately.
The `dependabot` branch collision has been removed with owner approval;
configuration and branch deletion alone do not establish working update jobs.
All configured ecosystems are documented as supported; no YAML change was
justified by the inspected failures. GitHub currently lists uv support as v0.11,
which does not prove compatibility with every uv 0.12.10 lockfile. Verify the next
actual jobs before concluding updater recovery.

Manual review still covers downloaded assets/hooks, OS packages, workflow runtime
version strings and service images, and the Dockerfile's uv `COPY --from` image
(the inspected upstream Docker parser handles `FROM` lines, not that reference).
See [GitHub ecosystem support](https://docs.github.com/en/code-security/dependabot/ecosystems-supported-by-dependabot/supported-ecosystems-and-repositories)
and the [Docker parser](https://github.com/dependabot/dependabot-core/blob/main/docker/lib/dependabot/docker/file_parser.rb).
Do not add speculative automation or downgrade uv to work around an unobserved
compatibility failure.

**Gate before any production rollout:** assess the known deployment risks and
approve the necessary minimal corrections and recovery procedure. Local dependency
updates may proceed after their phase approval without bundling broader deployment
changes.

### Phase 2 — Security Maintenance Release

**Status:** Not started. Proposed first implementation checkpoint for owner
approval: Python security maintenance, followed by infrastructure patches within
this same phase. Do not call the first checkpoint a completed Phase 2 release.

- Update the Docker Python 3.12 patch while keeping Debian 12 explicit
  (`3.12.14-slim-bookworm` candidate), and resolve architecture/tag/digest before
  pinning it and the existing uv 0.12.10 image. Do not silently adopt a different
  base distribution with a floating `slim` tag.
- Align root/service `requires-python` and their lock metadata to that Python
  floor. Keep Django on the 5.2 LTS patch line and target only the eight security
  entries above plus necessary solver coupling in the service lock. Review the
  pytest major migration explicitly; do not run an unrestricted lock upgrade or
  refresh unrelated root tools.
- Align release-test Python/uv versions and locked installs with PR validation.
  Keep deployment-control redesign and Action major upgrades out. The release
  workflow still has development test settings and PostgreSQL 16; the subsequent
  infrastructure checkpoint must address the planned PostgreSQL 15 alignment.
- Iterate in isolated local Docker containers. Use the owner's unchanged
  `data/db/db_2026-09-06_030001.sql.gz` backup for a separate restored PostgreSQL
  database, never overwrite the running development/reference databases or
  volumes. Keep private restore data and local credentials out of Git and logs.
  Retain the full-repository test mount workaround from Phase 0 rather than
  folding the Docker test-layout repair from Phase 4 into this patch.
- Before reviewing that checkpoint, run focused and aggregate tests, real
  PostgreSQL migrations/tests, dev/test/prod builds, controlled real-worker
  checks, the patch-level browser core and refreshed audits. Select any new
  pinned audit tools with owner approval; metadata queries alone are not the
  release gate. No production access or rollout is implied.

The complete Phase 2 scope remains:

1. Update Python within 3.12, Django within 5.2, uv pin and vulnerable Python
   transitive entries. Update pytest as an explicit security-driven major step
   with fixture/collection verification. Keep unrelated Python majors out.
2. Pin/rebuild supported PostgreSQL 15.19 and Redis 7.4.11 images/digests across
   local and CI. Do not attach an old database volume to a new major.
3. Update nginx to stable 1.30.4 with its own configuration/TLS checkpoint; do
   this early because it is internet-facing. Include underlying OS advisories.
4. Build dev/test/prod with reviewed inputs. Run the baseline browser core,
   full tests, real migrations, async smoke and image/Python/npm/vendor audit.

**Gate:** remediable security findings resolved and no new regression. Prepare
an early patch release so security fixes do not wait for optional larger
migrations. Deploy only after explicit approval and the separate deployment
safety assessment described above.

### Phase 3 — Application Libraries And Developer Tools

1. Refresh Python web/validation/logging packages in one bounded commit; verify
   account forms, static serving, error-reporting privacy and Gunicorn behavior.
2. Refresh Celery/Kombu/billiard, compatible Redis client, Beat and Flower as a
   coupled commit. Run real broker/worker/result/scheduler tests and migrations
   against the restored DB; keep exactly one isolated Beat with outbound jobs
   disabled except controlled test schedules.
3. Refresh pyTMD/SciPy/NumPy/xarray/timescale/pyproj and related native packages
   together where solver coupling requires it. Recompute a fixed date for a
   small representative spot set from stored constituents and extract at least
   one spot from actual FES files. Record time, peak memory, missing/NaN values,
   tide extrema and height differences. Investigate unexplained changes over
   1 cm or one minute; these are review triggers, not scientific accuracy claims.
4. Align root/service Ruff, hooks, mypy/stubs and pre-commit. Separate mechanical
   formatter fallout. First align Django stubs and plugin configuration, then
   assess remaining type errors. If broad typing repair exceeds this phase,
   present a named follow-up with explicit non-gating status and no new-error
   policy based on individual diagnostics, not just a smaller error count.

**Gate:** focused tests per commit, `make check`, `make test-all`, asset build,
real async/migration and numerical checks, reviewed type result and updated
audits. No SMTP/paid-provider traffic from the restored copy.

### Phase 4 — Current Python And Smaller Runtime Image

1. Move host project, CI, dev/test/prod images, `requires-python`, Ruff/mypy
   targets and documentation together to Python 3.14.7. Check Linux deployment
   architecture wheels and native imports before adopting it. Current host
   tests on 3.14 are encouraging, not proof of production worker compatibility.
2. Build a fresh supported slim runtime stage; copy the built environment,
   application and static output plus required shared libraries. Verify dynamic
   library dependencies and binary wheel contents. Keep non-root operation and
   `uv run --no-sync`; exclude test/dev packages, compilers and headers.
3. Repair/document the container test repository-layout assumption so the test
   target can be used reliably. Preserve production's service-only image.
4. Compare image size, rebuild time, worker peak RSS and page timings against
   the baseline. Avoid speculative worker tuning without measurement.

**Gate:** one `--pull --no-cache` production build, complete frozen installs,
native/tide tests, all runtime roles, health/static checks and vulnerability
scan pass. New supported OS libraries may legitimately change size; report
actual improvement rather than promising a percentage.

### Phase 5 — Frontend Toolchain And Browser Libraries

1. Pin Node 24/npm for project and build/CI. Upgrade Tailwind/PostCSS and their
   plugins, then run `npm ci`, production build and dev watch. Compare desktop
   and mobile screenshots before proceeding to browser-library changes.
2. Update Alpine and retain stable Leaflet with matching assets. Verify map,
   controls, keyboard focus, modal behavior and lazy-tab reinitialization.
3. Update HTMX independently; audit CSRF injection, same-origin behavior,
   request encoding, response/error handling and scripts/lifecycle on swaps.
   Test notes/preferences/favorites and list pagination through actual UI.
4. Update Plotly independently after reviewing both intervening major releases.
   Verify all Insights charts, tooltip/click interactions and resizing against
   the same restored records. Keep SVG condition-chart behavior separate.
5. Refresh download checksums from reviewed official release assets, record
   hashes, and prove a deliberate checksum mismatch fails the build.

**Gate:** complete browser matrix, clean first-party console/network, asset/hash
checks, npm/vendor audit and full application tests. Any intended visual change
needs explicit review; do not accept blanket screenshot replacement.

### Phase 6 — Redis And Production-Shaped Service Rehearsal

1. Evaluate Redis 8.10.1 after client updates. Review licensing, command/config
   compatibility, persistence and Celery broker semantics. If it offers no
   justified gain over supported 7.4, document an explicit reviewed retention
   decision with recheck date rather than silently skipping it.
2. Use a new isolated Redis volume. Rehearse AOF/RDB restore compatibility,
   retries, countdown, result expiry, reconnect and graceful worker restart.
   Do not assume an upgraded persistence file can be read by Redis 7.
3. Review current `allkeys-lru` policy for queue loss under memory pressure;
   test behavior before proposing any policy or result-store boundary change.
4. Run all production service roles locally with isolated DB/Redis/FES mounts,
   loopback-only published ports, disposable local TLS and captured email.
   Confirm nginx headers, static files, health and Flower's access boundary.

**Gate:** complete stateless-service release rehearsal and approved rollback
instructions. A Redis change is a separate persistence decision from PostgreSQL.
Do not claim eager-mode tests establish delivery or persistence guarantees.

### Phase 7 — PostgreSQL 18 Migration

1. Approve the platform-decision amendment and a measured downtime/data-loss
   policy. Prefer logical dump/restore for this small application unless the
   measured dataset makes it unsuitable; do not switch to pg_upgrade silently.
2. Rehearse with the untouched backup and a new PG18 volume; never reuse PG15's
   data directory. Check Docker PG18's changed `PGDATA`/volume layout against
   [official image instructions](https://hub.docker.com/_/postgres).
3. Restore with `ON_ERROR_STOP`, apply migrations, analyze, verify row counts,
   constraints, ownership, extensions/collations, sequences and foreign keys.
   Create/update a disposable session after restore to prove sequence validity.
4. Compare reference-account visible counts and key aggregates, query behavior,
   page timings and worker jobs; test timezone/DST and scientific records.
5. Measure dump/restore/migrate/validation time and peak disk usage. Rehearse
   backup **and restore again** on PG18 using the repository backup script,
   including its `pg_dump` client version and storage path assumptions.
6. Rehearse production cutover: stop writes, worker and Beat; take a final
   verified PG15 backup; restore to new PG18 volume; migrate/validate; start and
   smoke services; reopen traffic only after go/no-go approval. Keep PG15 volume,
   prior image and backup untouched for rollback.

**Gate:** local migration and rollback drill pass, with explicit downtime and
cutover approval. Before reopening writes, rollback is the preserved PG15
environment. After PG18 accepts writes, returning to PG15 can lose new data;
stop and reconcile/recover explicitly, never automate a downgrade or pretend
Git revert reverses database state. Align local/CI/prod and documentation only
with the approved migration. PG15 support means this phase can be explicitly
deferred without holding security fixes, but it remains an open scope decision.

### Phase 8 — Release, Verify, And Hand Back To Product Work

1. Review the complete diff and current inventory: no prototype modifications,
   unreviewed pins, secrets, audit exceptions without owners, or unfinished
   required checks. Run [pre-land review](../../.agents/skills/pre-land-review/SKILL.md)
   and [documentation review](../../.agents/skills/documentation-review/SKILL.md).
2. Record each accepted artifact SHA/digest and retain previous deployment
   images before release. Current VPS deployment builds from source; pinning
   base digests does not make apt/download sources fully reproducible or prove
   the rebuilt VPS image equals CI's. Record both image identities. Deploying
   CI-built images instead requires a separately approved registry/workflow
   boundary change.
3. Release in bounded windows: security maintenance after phase 2; updated
   application/runtime/frontend after phase 6; DB cutover after phase 7.
   A phase merge does not trigger a production release. Never push a tag until
   the exact merged commit and concrete release checklist are approved.
4. Install changed protected scripts from the reviewed revision, then perform
   the approved deployment. Verify migrations/schedules, all service roles,
   public TLS/headers, authenticated core pages and real controlled worker work.
5. Observe at least one intended scheduler cycle and a successful new backup;
   validate restored data from that backup. Record host/image versions and
   compare new errors, latency and memory with baseline. Revert application
   versions only if schema compatibility is established; use tested stateful
   recovery procedures for Redis/PostgreSQL.
6. Confirm Dependabot jobs actually propose updates and establish a weekly
   review cadence plus prompt security triage. Recheck vendor/hook releases
   explicitly. No blind auto-merge of major upgrades.
7. Resume PR 35, then PR 36, from updated main. Reconcile their Makefile/chart
   tests with the new toolchain; rerun their specific acceptance plans. Update
   the active-plan index and remove this plan after durable facts/runbooks are
   updated, retaining migration history only if it has operational value.

**Gate:** owner accepts release evidence and remaining documented exceptions;
all accepted phases complete, or named deferrals explicitly remain open.

## Common Validation And Stop Rules

- Per candidate: targeted behavioral tests first; per phase: `make check`,
  relevant asset/build tests and refreshed audits. Full browser matrix for
  frontend/runtime changes; smaller core replay for patch-only changes.
- `make test-all` at phase boundaries involving providers/scientific packages
  and before releases. Record live Open-Meteo failures separately and rerun only
  with an explained environmental change. The six live tests do not cover SMTP,
  StormGlass, Sentry or FES extraction; validate these boundaries explicitly.
- Run real PostgreSQL migrations/constraints and Redis/worker tests in isolated
  environments. `surfhub.settings.testing` deliberately uses SQLite, eager
  tasks and disabled migrations; it cannot prove these boundaries.
- Rebuild/recreate the local environment at each accepted version step; inspect
  actual process versions. A changed lockfile plus an old running container is
  not a completed upgrade. Preserve a clean original backup for repeated trials.
- Capture phase results under `data/dependency-refresh-2026-09-07/phase-N/` with
  commit SHA, commands/exit codes, versions, browser manifest, security report,
  migration effects, rollback and remaining limitations; summarize nonprivate
  evidence in the PR and update this plan's phase status.
- Stop for new data loss, changed ownership/authorization, unexplained numeric
  drift, failing required build/migration/health, missing security evidence, or
  an unapproved specification/architecture change. Never force a resolver,
  remove hashes, suppress tests or lower a threshold to obtain a green result.

## Completion Criteria

- [ ] Browser reference and before/after evidence cover the accepted matrix.
- [ ] Every maintained dependency surface has a tested update or explicit
  supported-version retention decision; `prototypes/` is unchanged.
- [ ] Applicable security findings are fixed or explicitly accepted with expiry.
- [ ] Local, CI and production version differences are intentional and recorded.
- [ ] Tests, real migrations/async jobs, native/FES checks, assets and production
  runtime validation pass; typing treatment is explicit and reviewed.
- [ ] PR CI cannot deploy, release identity/SSH/health boundaries are verified,
  and update automation works in actual GitHub runs.
- [ ] Approved stateful migrations include restore and rollback evidence.
- [ ] Each release and phase transition has explicit owner approval.
- [ ] Current architecture/decisions/runbooks reflect implemented changes, and
  PR 35/36 are resumed in their documented order.
