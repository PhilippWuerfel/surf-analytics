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

# Install dependencies from lock file
RUN uv sync --frozen

# Copy application files
COPY . .

# ----- DEV STAGE -----
FROM builder AS dev
# setup env vars
ENV LOG=1
# install test dependencies
RUN uv sync --frozen --extra test

CMD ["uv", "run", "python", "manage.py", "runserver", "0.0.0.0:8000"]

# ----- TEST STAGE -----
# Stages used for testing later in CI/CD pipeline
FROM builder AS test
# setup env vars
ENV LOG=1
# install test dependencies
RUN uv sync --frozen --extra test
CMD ["uv", "run", "pytest"]

# # ----- PROD STAGE -----
FROM builder AS prod
# usually you would copy app files, but for here we just copy test files
# setup env vars
ENV LOG=0
# create a non-root user and switch to it
RUN useradd produser
USER produser

# TODO handle static files
# TODO setup proper server (e.g. gunicorn)
