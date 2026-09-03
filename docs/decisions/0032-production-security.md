# ADR 032: Production security posture — fail-loud secrets, SSL/HSTS policy

[Decision index](README.md)

**Date**: 2026-06-14
**Status**: Active

**Decision**: Production must refuse to boot on misconfiguration rather than fall back to insecure defaults, and HTTPS/HSTS is enforced at both the Django and nginx layers.

- `SECRET_KEY` has **no default** in `base.py`. Production (`production.py`) raises `ImproperlyConfigured` if it is unset; development and testing supply an explicit `*-insecure-key-not-for-prod` fallback so local/CI runs work without configuration.
- Boolean environment flags are parsed via a tolerant `_envbool()` helper (accepts `1/true/yes/on`) instead of `int(...)`, which crashed on the intuitive `DEBUG=true`.
- Secure-by-default production flags: `SECURE_SSL_REDIRECT`, `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE` all default to `True`.
- `SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")` is set so Django sees TLS through the nginx reverse proxy and emits HSTS. `SECURE_HSTS_INCLUDE_SUBDOMAINS` and `SECURE_HSTS_PRELOAD` are enabled; nginx also sends `Strict-Transport-Security` on both vhosts.
- Dropped the deprecated `SECURE_BROWSER_XSS_FILTER` (the `X-XSS-Protection` header is ignored/harmful in modern browsers).
- Minimum password length raised from Django's default 8 to 12.

**Rationale**: The previous `SECRET_KEY = os.environ.get("SECRET_KEY", "fabulous secret")` default was inherited by production, so a missing env var would silently sign sessions/tokens with a public key. Failing loud surfaces misconfiguration at deploy time instead of shipping a forgeable key. SSL/HSTS was effectively disabled because the proxy header was commented out, so Django never considered requests secure. Trusting `X-Forwarded-Proto` is safe here: clients cannot reach Django directly — nginx is the only ingress.

**Alternatives considered**:
- *Keep an insecure default and rely on deploy discipline*: rejected — the whole class of "forgot to set the key" failures stays silent.
- *Enforce HTTPS only at nginx*: rejected — defense-in-depth is cheap, and Django-layer secure-cookie/redirect behavior depends on `request.is_secure()` being correct.
