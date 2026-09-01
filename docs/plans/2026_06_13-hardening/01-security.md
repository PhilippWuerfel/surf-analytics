# Security Findings

Part of the [hardening initiative](00-overview.md). Severity: 🔴 Critical · 🟠 High · 🟡 Medium · ⚪ Low.
Each finding: **Problem** (with code) → **Reasoning** → **Fix**, plus **Tradeoffs** where a real
choice exists. Rollout order is in [`04-implementation-plan.md`](04-implementation-plan.md).

---

## 1. Secrets & configuration

### S1 — `SECRET_KEY` has an insecure default that ships to production — 🔴

**Problem.** `services/surfhub/surfhub/settings/base.py:54`
```python
SECRET_KEY = os.environ.get("SECRET_KEY", default="fabulous secret")
```
`production.py` does `from .base import *`, so this default is inherited in prod.

**Reasoning.** If `SECRET_KEY` is unset in the prod environment, the app boots with the
publicly-known string `"fabulous secret"`. That key signs session cookies, password-reset
tokens, and CSRF tokens — a known key enables session forgery and full account takeover. The
fallback *hides* the misconfiguration instead of refusing to start.

**Fix.** Remove the default in `base.py`; require it in prod, allow a dev-only fallback.
```python
# base.py
SECRET_KEY = os.environ.get("SECRET_KEY")
# development.py
SECRET_KEY = SECRET_KEY or "dev-insecure-key-not-for-prod"
# production.py
from django.core.exceptions import ImproperlyConfigured
if not SECRET_KEY:
    raise ImproperlyConfigured("SECRET_KEY environment variable is required")
```

---

### S2 — `SECURE_SSL_REDIRECT` defaults OFF; `DEBUG`/SSL flags parse as `int` — 🟠

**Problem.** `services/surfhub/surfhub/settings/production.py:6,51` and `.envs/.app.prod.example:26`
```python
DEBUG = int(os.environ.get("DEBUG", default=0))
SECURE_SSL_REDIRECT = int(os.environ.get("SECURE_SSL_REDIRECT", default=0))
```
The prod example also ships `SECURE_SSL_REDIRECT=0`.

**Reasoning.** Two problems: (1) HTTPS enforcement defaults to off and is left entirely to
nginx's `return 301` (`nginx/prod/surfpulse.conf:15`) — that redirect *is* present, so this is
defense-in-depth rather than an open hole, but Django shouldn't default-trust plain HTTP.
(2) `int("true")` raises `ValueError` at boot — anyone who sets the intuitive `DEBUG=true`
crashes the app. The parser is fragile.

**Fix.** Robust bool parser, secure defaults:
```python
def _envbool(name, default=False):
    return os.environ.get(name, str(int(default))).strip().lower() in ("1", "true", "yes", "on")

DEBUG = _envbool("DEBUG", False)
SECURE_SSL_REDIRECT = _envbool("SECURE_SSL_REDIRECT", True)
SESSION_COOKIE_SECURE = _envbool("SESSION_COOKIE_SECURE", True)
CSRF_COOKIE_SECURE = _envbool("CSRF_COOKIE_SECURE", True)
```

---

### S3 — `SECURE_PROXY_SSL_HEADER` commented out → Django never sees HTTPS → no HSTS — 🟠

**Problem.** `services/surfhub/surfhub/settings/production.py:53-57`
```python
# SECURE_HSTS_INCLUDE_SUBDOMAINS = True
# SECURE_HSTS_PRELOAD = True
# SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

**Reasoning.** nginx terminates TLS and forwards over HTTP. With `SECURE_PROXY_SSL_HEADER`
commented out, `request.is_secure()` is always `False`, so Django's `SecurityMiddleware`
**never emits the HSTS header** (`SECURE_HSTS_SECONDS` is set but only applied on secure
requests). nginx's HSTS header is *also* disabled (S4). Net result: **HSTS is sent nowhere**,
leaving first-contact SSL-strip / downgrade exposure.

**Fix.** Trust the proxy header (safe: nginx sets `X-Forwarded-Proto $scheme` at
`surfpulse.conf:48` and clients can't reach Django directly), and enable full HSTS:
```python
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
```
Then raise `SECURE_HSTS_SECONDS` in `.envs/.app.prod` from `300` (`.app.prod.example:31`) to
`31536000` once verified. Also drop the deprecated `SECURE_BROWSER_XSS_FILTER` (`production.py:56`)
— the `X-XSS-Protection` header is ignored/harmful in modern browsers.

---

### S4 — nginx HSTS header is commented out **and syntactically broken** — ⚪

**Problem.** `nginx/prod/surfpulse.conf:36` and `:81` (both vhosts)
```nginx
# add_header Strict-Transport-Security "max-age=31536000;
```
The string is unterminated — uncommenting as-is makes nginx fail to start.

**Reasoning.** Pairs with S3; with both layers disabled there is no HSTS at all.

**Fix.**
```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

---

### S5 — Committed dev secrets are weak (boundary note) — ⚪

**Problem.** `.envs/.app.dev:2` `SECRET_KEY=foobarfoo`; `.envs/.app.dev:8` /
`.envs/.postgres.dev:3` `POSTGRES_PASSWORD=surfhub`. The same throwaway values are hardcoded as
CI env in `.github/workflows/deploy-production.yml`.

**Reasoning.** Dev-only committed secrets are acceptable. The only real risk is a dev value
silently reaching prod — which **S1** closes by making prod hard-fail on a missing key. No
separate action beyond S1.

**Fix.** None beyond S1; keep dev/CI secrets clearly throwaway.

---

## 2. Authentication & accounts

### A1 — No rate limiting / lockout on any auth endpoint — 🟠

**Problem.** `services/surfhub/users/urls.py` exposes login, signup, password reset, and
resend-verification with no throttling. Confirmed: no `django-axes`/`django-ratelimit` in deps
or lock.

**Reasoning.** Login is open to credential stuffing/brute force; the default `/admin/` login
inherits this. `password_reset` and `resend_verification_email` both call `send_mail` with no
cap — an attacker can email-bomb any address and burn the SMTP quota cheaply.

**Fix.** Add lockout + per-IP/per-email throttling; the mail endpoints are most urgent.

**Tradeoffs.**
- **`django-axes`** — DB-backed login lockout with an admin UI and audit trail. Strong for login,
  heavier (DB writes per attempt), doesn't cover arbitrary views well.
- **`django-ratelimit`** — lightweight, cache-backed (Redis), decorator-per-view, ideal for the
  send-mail endpoints. No built-in lockout/audit UI.
- **Recommendation: both** — `axes` for login, `ratelimit` for the mail endpoints. The cost is
  two deps and a Redis cache backend (the commented-out `CACHES` block in `production.py:77-82`
  can be enabled for this).

---

### A2 — Email verification token never expires — 🟠

**Problem.** `services/surfhub/users/models.py` generates `secrets.token_urlsafe(32)` and
`users/views.py:116-137` validates it with a plain equality lookup:
```python
user = get_object_or_404(CustomUser, email_verification_token=token)
...
user.email_verification_token = None  # cleared on use → single-use, good
```
Entropy is strong (~256 bits) and it's single-use, but there is **no timestamp and no expiry**.

**Reasoning.** A verification link leaked from an inbox or a proxy log activates the account
forever. The UI text even says "expired verification link" while nothing enforces expiry.

**Fix.** Two viable approaches (see Tradeoffs); both reject stale links.

**Tradeoffs.**
- **Stateless signed token** (`django.core.signing` / `PasswordResetTokenGenerator` pattern):
  no DB column, expiry via `PASSWORD_RESET_TIMEOUT`, nothing to clean up.
  *Con:* changes the token format and the verify view; can't be revoked server-side before expiry
  (acceptable for email verification).
- **Add `email_verification_sent_at` timestamp** and reject tokens older than N hours:
  smallest diff, keeps the existing flow and the revoke-on-use behavior.
  *Con:* keeps a credential column in the DB and the manual cleanup.
- **Recommendation: stateless signed token** — removes the column and the whole class of
  "stale token in DB" problems.

---

### A3 — Account enumeration in resend-verification (and signup) — 🟠

**Problem.** `services/surfhub/users/views.py:148-167`
```python
except CustomUser.DoesNotExist:
    messages.error(request, "No account found with this email address or email already verified.")
...
if user.is_active:
    messages.error(request, "This email is already verified.")
```
Signup similarly leaks "email already registered" via form errors. (Django's built-in
password-reset view is already enumeration-safe.)

**Reasoning.** Distinct responses let an attacker discover which emails are registered and their
verification state — useful for targeted phishing/credential stuffing.

**Fix.** Return one generic message regardless of outcome:
> "If an unverified account exists for this email, a verification link has been sent."

Apply the same neutral response on signup (email the existing user a notice instead of revealing
the collision in the form).

---

### A4 — Default 8-char password minimum; admin can read/set the verification token — ⚪

**Problem.** `base.py:152-165` uses `MinimumLengthValidator` with no `OPTIONS` (min length 8).
`users/admin.py` exposes `email_verification_token` as an editable field.

**Reasoning.** 8 chars is borderline; the token is a credential that admins shouldn't casually
read/set (low, since admins are trusted).

**Fix.** `{"NAME": "...MinimumLengthValidator", "OPTIONS": {"min_length": 12}}`; move
`email_verification_token` to `readonly_fields` (ideally exclude it).

---

## 3. Authorization

### Z1 — `spot_favorite_toggle` and `spot_notes_save` skip the `can_view_spot` check — 🟡

**Problem.** `services/surfhub/surf/views.py:663-690`
```python
@login_required
@require_http_methods(["POST"])
def spot_favorite_toggle(request, spot_id):
    spot = get_object_or_404(SurfSpot, id=spot_id)          # ← no can_view_spot
    prefs = UserSurfSpotPreferences.for_user_spot(request.user, spot)
    ...
def spot_notes_save(request, spot_id):
    spot = get_object_or_404(SurfSpot, id=spot_id)          # ← no can_view_spot
```
Every sibling endpoint (`spot_preferences_save` at `views.py:698`, `_partial`, `_suggest`) calls
`can_view_spot`. These two don't.

**Reasoning.** `for_user_spot` will `get_or_create` a prefs row against **any** spot id —
including another user's private spot — and the returned partial confirms the spot exists. Impact
is limited (a user only writes to their own prefs row and learns a private spot id exists / can
favorite it), but it's an authorization inconsistency and a private-spot existence leak.

**Fix.** Add the guard the siblings already use:
```python
spot = get_object_or_404(SurfSpot, id=spot_id)
if not can_view_spot(request.user, spot):
    return HttpResponse("")
```

---

### Z2 — Unvalidated redirect to `Referer` — ⚪

**Problem.** `services/surfhub/surf/views.py:894-897` (`spot_check_delete`)
```python
referer = request.META.get("HTTP_REFERER")
if referer:
    return redirect(referer)
```

**Reasoning.** `Referer` is attacker-influenceable. The endpoint is POST + CSRF-protected +
`@login_required`, so practical exploitation is limited, but the redirect target is unvalidated.

**Fix.**
```python
from django.utils.http import url_has_allowed_host_and_scheme
if referer and url_has_allowed_host_and_scheme(referer, {request.get_host()}):
    return redirect(referer)
return redirect("surf:spot_detail", spot_id=...)
```

---

### Z3 — Prometheus `/metrics` and `/health` are unauthenticated — ⚪

**Problem.** `services/surfhub/surfhub/urls.py` mounts `django_prometheus` metrics at the site
root with no auth.

**Reasoning.** On the public domain this exposes internal request/DB timing to anyone. (Lower
priority now that the Grafana/Prometheus scrape stack isn't deployed — but the endpoint is still
live in the app.)

**Fix.** Restrict `/metrics` (and `/health`) to the internal network via an nginx
`location` `allow`/`deny`, or drop the metrics route from the public urlconf until scraping is
re-enabled.

---

## 4. Dependency & supply-chain

### D1 — `gunicorn` installed unpinned at image-build time, defeating the frozen lock — 🔴

**Problem.** `services/surfhub/Dockerfile:90`
```dockerfile
RUN uv add gunicorn
```
This runs **after** `uv sync --frozen` (line 50). `gunicorn` is in **no** lockfile
(`grep 'name = "gunicorn"'` over both locks returns nothing).

**Reasoning.** The production WSGI server is pulled unpinned on every build and mutates
`pyproject.toml`/lock inside the image non-reproducibly. A regressed or compromised gunicorn
release lands straight in prod with no review. (Gunicorn 23.0.0 fixed request-smuggling
CVE-2024-1135 / CVE-2024-6827 — pinning guarantees a fixed line.)

**Fix.** Add to `[project.dependencies]`, re-lock, delete the `RUN`:
```toml
"gunicorn~=23.0",
```
```bash
uv lock   # then remove Dockerfile:90
```

**Tradeoffs.** Pinning (`~=23.0`) buys reproducibility and reviewable upgrades at the cost of
manual version bumps. Given a security-sensitive runtime component, reproducibility wins clearly.

---

### D2 — Floating `:latest` tag on the uv build toolchain — 🟠

**Problem.** `services/surfhub/Dockerfile:43`
```dockerfile
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv
```

**Reasoning.** The build toolchain silently changes on every **prod** build — not reproducible,
pulls unreviewed updates (supply-chain risk). The app's other images are already pinned.

> The observability images (`prom/prometheus:latest`, `grafana/alloy:latest`,
> `grafana/grafana:latest`) are also `:latest`, but that stack is **not deployed** — see the
> deferred note at the end of this document.

**Fix.** Pin by version or digest:
```dockerfile
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /bin/uv
```

**Tradeoffs.** Same reproducibility-vs-freshness trade as D1; pin and bump deliberately.

---

### D3 — Postgres major-version skew: prod runs 15, CI tests on 16 — 🟠

**Problem.** Runtime `postgres:15-alpine` (`docker-compose.yml:10`, `docker-compose.prod.yml:11`)
vs CI `postgres:16` (`deploy-production.yml`).

**Reasoning.** CI validates a different engine than production runs — a class of bugs (planner
behavior, type/collation changes) can pass CI and fail in prod.

**Fix.** Standardize one major across dev/prod/CI; pin to a patch/digest.

**Tradeoffs.**
- **Bump to `postgres:17-alpine` now** — early-stage, no data to migrate, cheap, and gets the
  current stable line. *Con:* one more change in this cycle.
- **Defer, but align CI to 15** — minimal churn now. *Con:* stays on an older major; bump later
  costs the same.
- **Recommendation: bump to 17 now** while there's no data-migration cost.

---

### D4 — Unpinned version specifiers; `requests` floats to 2.33.1 — 🟡

**Problem.** `services/surfhub/pyproject.toml`: `django-tailwind`, `django-browser-reload`,
`requests`, `psycopg2-binary` have **no** version specifier. The lock currently resolves
`requests` to `2.33.1`.

**Reasoning.** Floor-only/`>=`/unpinned specs let `uv lock` pull arbitrary newer (possibly
breaking or compromised) versions on every re-lock. The lock protects runtime today, but D1's
`uv add` and any re-lock bypass that protection.

**Fix.** Give every direct dep a bounded specifier (`~=` or `>=x,<y`). Pin `requests>=2.32.4`
(includes the CVE-2024-47081 `.netrc` credential-leak fix; 2.33.1 already satisfies it — confirm
2.33.1 is the intended resolution when re-locking — **(verify)**).

---

### D5 — `django-browser-reload` (and `debugpy`) ship in the prod image — 🟡

**Problem.** `services/surfhub/pyproject.toml` lists `django-browser-reload` with a literal
`# REMOVE IN PRODUCTION` comment, but the prod stage builds `FROM builder` (`Dockerfile:82`) which
ran `uv sync --frozen` with all default deps — so the dev tooling is in the prod image.

**Reasoning.** Dev/debug tooling in prod is unnecessary attack surface and image bloat.

**Fix.** Move them into a `dev` dependency group so the prod stage installs base deps only:
```toml
[dependency-groups]
dev = ["django-browser-reload>=1.18", "debugpy>=1.8"]
```
The dev/test stages add `--group dev`; the prod stage's `uv sync --frozen` excludes it.

---

## 5. Container & infrastructure

### I3 — Dev compose publishes DB / Redis / debugpy to `0.0.0.0` — 🟡

**Problem.** `docker-compose.yml`: Postgres `5432:5432`, Redis `6379:6379`, debugpy `5678:5678`
(plus the unused observability ports). Prod is correct — db/redis/flower use `expose`, not `ports`.

**Reasoning.** Publishing to all interfaces is a poor default; on a shared/explored network these
become reachable. Low risk on a laptop behind NAT, but trivially avoidable.

**Fix.** Bind to localhost: `127.0.0.1:5432:5432`, `127.0.0.1:6379:6379`, `127.0.0.1:5678:5678`.

---

### I4 — Prod image carries the build toolchain; tide prototype runs as root — 🟡

**Problem.** `services/surfhub/Dockerfile:38` installs `build-essential curl` in `builder`, and
`prod` is `FROM builder` (line 82), so the compiler toolchain ships in prod. (The prod stage does
add a non-root `app` user at `:104-107` — good.) Separately, `prototypes/tide/Dockerfile` has no
`USER` (runs as root), uses floating `python:3.12-slim`, and unbounded `pip >=` floors.

**Reasoning.** A compiler toolchain in the runtime image is extra attack surface and size.

**Fix.** Add a clean runtime stage that copies only `.venv-docker` + app code + built static,
without `build-essential`. Pin + add a non-root `USER` to the tide prototype (low priority — it's
a prototype).

**Tradeoffs.** A true multi-stage runtime cuts image size and surface but adds Dockerfile
complexity (managing the venv/static copy). Worth it for the main image; the tide prototype can
stay as-is until promoted out of `prototypes/`.

---

### I5 — DB connections don't require TLS; Redis has no auth — 🟡

**Problem.** `base.py:124-133` has no `OPTIONS={"sslmode": "require"}`; `base.py:136-137` uses
`redis://redis:6379/0` with no password.

**Reasoning.** Acceptable **only** because both sit on a private Docker network. If that boundary
ever weakens (host networking, a shared network, a misconfigured firewall), DB credentials and
Celery payloads travel unencrypted/unauthenticated.

**Fix.** In `production.py`: `DATABASES["default"]["OPTIONS"] = {"sslmode": "require"}`; use
`rediss://` + a Redis password.

**Tradeoffs.** Defense-in-depth with low marginal value while everything is on one private
network, but cheap to add and removes a latent footgun. Reasonable to defer behind higher-severity
items.

---

### I6 — CI/CD: `StrictHostKeyChecking no`, `sudo` deploy, no image scan — ⚪

**Problem.** `.github/workflows/deploy-production.yml` disables SSH host-key verification
(MITM on the deploy channel), runs `sudo /opt/deployment-scripts/*.sh` over SSH, and has no
container vulnerability scan or SBOM gate.

**Reasoning.** A leaked deploy key + no host-key pinning is a path to remote root; no scan means
known-vuln images can ship.

**Fix.** Pre-populate `~/.ssh/known_hosts` with the VPS host key; scope the deploy key to a
restricted command; add a Trivy scan step that fails on HIGH/CRITICAL.

---

### I7 — Missing container defense-in-depth; no nginx rate limiting / `server_tokens off` — ⚪

**Problem.** No compose service sets `security_opt: ["no-new-privileges:true"]` or
`cap_drop: ["ALL"]`. nginx lacks `limit_req` (the 20 MB CSV upload at `surfpulse.conf:42` is
unthrottled), `server_tokens off;`, and a real CSP beyond `frame-ancestors 'self'`.

**Reasoning.** Hardening hooks that cost little and limit blast radius / abuse.

**Fix.** Add `no-new-privileges` + `cap_drop: ["ALL"]` to prod app/celery/nginx; add
`server_tokens off;` and a `limit_req_zone` on `location /`. A full CSP (`default-src 'self';
script-src 'self'`) is feasible since JS is self-hosted (Dockerfile `fetch-vendor-js.sh`) — audit
inline scripts first.

---

## Deferred — observability stack not currently deployed

The Grafana/Prometheus/Alloy/Loki stack exists only in `docker-compose.yml` (dev) and is **absent
from `docker-compose.prod.yml`** — it is not in use. So the previously-flagged
**Grafana anonymous-admin** config (`docker-compose.yml:178-179`,
`GF_AUTH_ANONYMOUS_ENABLED=true` + `GF_AUTH_ANONYMOUS_ORG_ROLE=Admin`) and the `:latest`
observability images are **not a live exposure**.

Before this stack is ever exposed: disable Grafana anonymous-admin, set an admin password, pin the
`:latest` images (prometheus/alloy/grafana), and bind the dev ports to `127.0.0.1`. No action
while it's unused.

## Note — Flower auth (already handled)

Flower enforces HTTP basic auth in production via `FLOWER_BASIC_AUTH`
(`docker-compose.prod.yml:146-156` runs the flower service with `env_file: ./.envs/.app.prod`, and
Celery Flower reads that var). nginx does not need its own `auth_basic`. Local dev intentionally
runs Flower without auth — **no change wanted**. The only ⚪ residual: confirm the real
`.envs/.app.prod` value is a strong secret, not the `CHANGE_ME` placeholder from
`.app.prod.example:23`.
