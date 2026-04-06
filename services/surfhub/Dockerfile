# ----- CSS BUILD STAGE -----
# Node 22 LTS + slim (glibc) for Tailwind v4.2 native bindings
FROM node:22-slim AS css-builder

WORKDIR /app

# Copy package files for CSS build
COPY theme/static_src/package*.json ./theme/static_src/
COPY theme/static_src/postcss.config.js ./theme/static_src/
COPY theme/static_src/tailwind.config.js ./theme/static_src/

# Install CSS build dependencies
RUN cd theme/static_src && npm ci

# Copy CSS source files
COPY theme/static_src/src ./theme/static_src/src

# Copy template files so Tailwind can scan them for classes
COPY templates ./templates
COPY surf/templates ./surf/templates
COPY theme/templates ./theme/templates

# Build production CSS (run from theme/static_src directory)
RUN cd theme/static_src && npm run build

# ----- BASE BUILD STAGE -----
FROM python:3.12.3-slim AS builder

# set work directory
WORKDIR /app

# set up environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1

RUN apt-get update \
    # dependencies for building Python packages
    && apt-get install -y build-essential curl \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# Copy project configuration and lock file
COPY pyproject.toml uv.lock ./

# Install dependencies from lock file to Docker-specific venv
ENV UV_PROJECT_ENVIRONMENT=/app/.venv-docker
RUN uv sync --frozen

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
ENV UV_PROJECT_ENVIRONMENT=/app/.venv-docker
# install test dependencies
RUN uv sync --frozen --extra test

CMD ["uv", "run", "python", "manage.py", "runserver", "0.0.0.0:8000"]

# ----- TEST STAGE -----
# Stages used for testing later in CI/CD pipeline
FROM builder AS test
# setup env vars
ENV LOG=1
ENV UV_PROJECT_ENVIRONMENT=/app/.venv-docker
# install test dependencies
RUN uv sync --frozen --extra test
CMD ["uv", "run", "pytest"]

# ----- PROD STAGE -----
FROM builder AS prod

# Install production dependencies
RUN apt-get update \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

# Install Gunicorn for production
RUN uv add gunicorn

# Setup env vars
ENV LOG=0

# Create static files directory (matching Django STATIC_ROOT)
RUN mkdir -p /app/static

# Set Django settings for collectstatic during build
ENV DJANGO_SETTINGS_MODULE=surfhub.settings.production

# Collect static files
RUN uv run python manage.py collectstatic --noinput

# Create a non-root app user with proper home directory and switch to it
RUN addgroup --system app && adduser --system --group app --home /app
RUN chown -R app:app /app
USER app

    # Default production command
CMD ["uv", "run", "gunicorn", "surfhub.wsgi:application", "--bind", "0.0.0.0:8000", "--workers", "2"]
