# PR 1 - Production Runtime Hardening

**Status:** [In review (#34)](https://github.com/PhilippWuerfel/surf-analytics/pull/34)
**Branch:** `chore/production-hardening`
**Base:** latest `main`
**Source material:** `6424e0b`, `ad4b856`

The source commits landed on `main` through PR #32. This workstream is now a
focused corrective follow-up for the findings that remained after that merge.

## Goal

Land the valuable production security and container changes without the current dependency-sync regression or unrelated audit material.

## Scope

- Production `SECRET_KEY` must fail loudly when absent.
- Environment booleans must parse explicit true/false values predictably.
- Production SSL redirect, secure cookies, proxy handling, and HSTS defaults must be coherent.
- Password minimum length and user-facing guidance must agree.
- Gunicorn must be declared and resolved through `pyproject.toml` and `uv.lock`.
- Development-only dependencies must not be installed in the production image.
- Production build and runtime commands must not trigger an implicit `uv sync`.
- Relevant production examples, README guidance, tests, and ADR text must match implementation.

## Excluded Source Material

- Do not port `docs/plans/2026_06_13-hardening/` as a whole.
- Do not claim unimplemented hardening phases are complete.
- Do not include agent, seed, baseline, button, or chart changes.
- Do not revisit rejected image-pinning or development-port decisions unless separately requested.

## Required Design

### Settings

- Keep development and test fallback keys local to those settings modules.
- Raise `ImproperlyConfigured` when production has no usable `SECRET_KEY`.
- Use one tested boolean parser for security-related environment variables.
- Keep production defaults secure while allowing explicit deployment overrides.

### HSTS Ownership

- Choose one authoritative layer for `Strict-Transport-Security`.
- Prefer nginx as the externally visible authority if it terminates TLS.
- Avoid duplicate HSTS headers from nginx and Django.
- Keep `max-age`, `includeSubDomains`, and `preload` consistent with the ADR and environment examples.

### Production Dependency Isolation

- Keep `UV_PROJECT_ENVIRONMENT=/app/.venv-docker` explicit.
- Install locked runtime dependencies with `uv sync --frozen --no-default-groups`.
- Use `uv run --no-sync ...` or direct virtualenv executables for `collectstatic`, Gunicorn, and production Compose commands.
- Ensure development and test stages explicitly synchronize only the groups they need.
- Do not allow production startup to access the network for dependency resolution.

## Expected Files

- `.envs/.app.prod.example`
- `nginx/prod/surfpulse.conf`
- `docker-compose.prod.yml` if production commands require `--no-sync`
- `services/surfhub/Dockerfile`
- `services/surfhub/pyproject.toml`
- `services/surfhub/uv.lock`
- `services/surfhub/surfhub/settings/base.py`
- `services/surfhub/surfhub/settings/development.py`
- `services/surfhub/surfhub/settings/production.py`
- `services/surfhub/surfhub/settings/testing.py`
- `services/surfhub/templates/registration/password_change_form.html`
- focused settings/build tests
- `docs/DECISIONS.md`
- `README.md` only where deployment behavior changes

## Test Cases

- Production settings import fails without `SECRET_KEY`.
- Production settings accept a supplied secret.
- Boolean parsing covers true, false, invalid, and absent values.
- Secure defaults are enabled in production and disabled where explicitly required for tests/development.
- Password validation rejects 8-11 characters and UI guidance states 12.
- The production image contains Gunicorn and excludes `ruff`, `mypy`, `debugpy`, and `django-browser-reload`.
- `collectstatic` succeeds without persisting its throwaway build key.
- Starting the production command does not alter the environment or synchronize dependencies.
- Only one HSTS header is visible through nginx.

## Verification

- Run focused settings tests.
- Run `make check`.
- Run `make smoke`.
- Run the production Django deploy check with a temporary secret.
- Build the production target and inspect the installed package set.
- Start the image with networking unavailable after build and confirm Gunicorn starts.
- Inspect response headers through nginx.

## Acceptance Criteria

- Production cannot boot with an absent secret.
- Security settings and UI copy agree.
- Exactly one coherent HSTS policy is emitted.
- Production dependencies come only from the lock and exclude development groups.
- No production `uv run` invocation performs synchronization.
- The PR contains no agent workflow, fixture, visual baseline, or unrelated UI work.
