.PHONY: setup configure install assets vendor lint format format-fix test test-all test-live-providers test-postgres test-coverage check ci typecheck up down logs migrate smoke

SVC := services/surfhub

# --- Install ---

setup: configure install assets

configure:
	@test -f .envs/.secrets.dev || cp .envs/.secrets.dev.example .envs/.secrets.dev

install:
	cd $(SVC) && uv sync --extra test

assets: vendor
	cd $(SVC)/theme/static_src && npm ci && npm run build

vendor:
	cd $(SVC) && bash scripts/fetch-vendor-js.sh

# --- Lint & Format ---

lint:
	cd $(SVC) && uv run ruff check .

format:
	cd $(SVC) && uv run ruff format --check .

format-fix:
	cd $(SVC) && uv run ruff format .

# --- Test ---

test:
	cd $(SVC) && uv run pytest -m "not integration and not live_provider"

# Explicitly includes real external-provider requests.
test-all:
	cd $(SVC) && uv run pytest --run-live-providers

test-live-providers:
	cd $(SVC) && uv run pytest --run-live-providers -m live_provider

# Uses this checkout's Compose database unless POSTGRES_HOST/POSTGRES_PORT are set (as in CI).
test-postgres:
	port="$${POSTGRES_PORT:-$$(docker compose port db-postgres 5432)}" && \
	cd $(SVC) && POSTGRES_HOST="$${POSTGRES_HOST:-localhost}" POSTGRES_PORT="$${port##*:}" \
		DJANGO_SETTINGS_MODULE=surfhub.settings.testing_postgres uv run pytest -m "not integration and not live_provider"

test-coverage:
	cd $(SVC) && DJANGO_SETTINGS_MODULE=surfhub.settings.testing uv run pytest -m "not integration and not live_provider" --cov --cov-report=term --cov-report=xml

# --- Type Check ---

typecheck:
	cd $(SVC) && uv run mypy surf/ weather/ users/ surfhub/

# --- Aggregate ---

check: lint format test
ci: check

# --- Docker ---

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

migrate:
	docker compose exec surfhub uv run python manage.py migrate

smoke: up migrate
	@echo "Waiting for surfhub..."
	@port=$$(docker compose port surfhub 8000); port=$${port##*:}; \
	attempt=0; until curl --fail --silent "http://localhost:$$port/health/" >/dev/null; do \
		attempt=$$((attempt + 1)); \
		if [ $$attempt -ge 30 ]; then echo "=> Smoke test FAILED"; exit 1; fi; \
		sleep 1; \
	done
	@echo "=> Smoke test passed"
