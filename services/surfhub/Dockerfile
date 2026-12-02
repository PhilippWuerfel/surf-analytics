# ----- CSS BUILD STAGE -----
# Node 26 + slim (glibc) for Tailwind v4.2 native bindings
FROM node:26.13.1-slim@sha256:e6bedef217677b276c591795e169840edd9096dbf13f29df8ef8d1856b8820bc AS css-builder

WORKDIR /app

# Copy package files for CSS build
COPY theme/static_src/package*.json ./theme/static_src/

# Install CSS build dependencies
RUN cd theme/static_src && npm ci

# Copy CSS source files
COPY theme/static_src/src ./theme/static_src/src

# Copy templates and form widgets so Tailwind can scan them for classes
COPY templates ./templates
COPY surf/templates ./surf/templates
COPY surf/forms.py surf/widgets.py ./surf/

# Build production CSS (run from theme/static_src directory)
RUN cd theme/static_src && npm run build

# ----- BASE BUILD STAGE -----
FROM python:3.14.7-slim-trixie@sha256:cad9a2c871761c413caa6fdd6441c783451e740a48aaeba60ae62a8b53525ef6 AS builder

# set work directory
WORKDIR /app

# set up environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    # Build dependencies and available fixes for inherited Debian packages.
    && apt-get install -y --no-install-recommends \
        build-essential curl libpcre2-8-0 \
        gzip libc6 libsqlite3-0 libssh2-1t64 libssl3t64 \
        linux-libc-dev openssl openssl-provider-legacy perl \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:0.12.10@sha256:2bb3ebca0a796a155094a27773d290c4b074572e6107f171d88d086682fd2500 /uv /bin/uv

# Patch the pip bundled with Python; application dependencies remain in uv.lock.
RUN uv pip install --python /usr/local/bin/python --no-cache pip==26.2.1

# Copy project configuration and lock file
COPY pyproject.toml uv.lock ./

# Install dependencies from lock file to Docker-specific venv.
# --no-default-groups excludes the dev dependency group (ruff/mypy/django-stubs)
# so it never reaches the prod image; dev/test stages re-sync to add it.
ENV UV_PROJECT_ENVIRONMENT=/app/.venv-docker
RUN uv sync --locked --no-default-groups

# Copy application files
COPY . .

# Download vendored JS/CSS dependencies (self-hosted instead of CDN)
RUN bash scripts/fetch-vendor-js.sh

# Copy built CSS from css-builder stage
COPY --from=css-builder /app/theme/static/css/dist /app/theme/static/css/dist

# ----- DEV STAGE -----
FROM builder AS dev
# setup env vars
ENV LOG=1
# Outside /app: Compose bind-mounts the source there, which would hide this
# platform-specific environment and make uv rebuild it into the host checkout.
ENV UV_PROJECT_ENVIRONMENT=/opt/venv
# install test dependencies
RUN uv sync --locked --extra test

CMD ["uv", "run", "python", "manage.py", "runserver", "0.0.0.0:8000"]

# ----- TEST STAGE -----
# Stages used for testing later in CI/CD pipeline
FROM builder AS test
# setup env vars
ENV LOG=1
ENV UV_PROJECT_ENVIRONMENT=/app/.venv-docker
# install test dependencies
RUN uv sync --locked --extra test
CMD ["uv", "run", "pytest"]

# ----- PROD STAGE -----
FROM builder AS prod

# gunicorn is a pinned project dependency installed in the builder stage (see
# pyproject.toml) — no install step needed here.

# Setup env vars
ENV LOG=0

# Create static files directory (matching Django STATIC_ROOT)
RUN mkdir -p /app/static

# Set Django settings for collectstatic during build
ENV DJANGO_SETTINGS_MODULE=surfhub.settings.production

# Collect static files. Production settings now hard-fail without SECRET_KEY, but
# collectstatic only needs settings to import (it writes no secrets). Provide a
# throwaway key scoped to THIS RUN only — it is not persisted as an image ENV, and
# the real SECRET_KEY is injected at runtime via env_file.
RUN SECRET_KEY="build-time-collectstatic-placeholder" \
    uv run --no-sync python manage.py collectstatic --noinput

# Create a non-root app user with proper home directory and switch to it
RUN addgroup --system app && adduser --system --group app --home /app
RUN chown -R app:app /app
USER app

# Default production command
CMD ["uv", "run", "--no-sync", "gunicorn", "surfhub.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2"]
