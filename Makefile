.PHONY: setup configure doctor install assets vendor lint format format-fix docs-check test test-all check ci typecheck up down logs migrate smoke

SVC := services/surfhub

# --- Install ---

setup: configure install assets

configure:
	@test -f .envs/.secrets.dev || cp .envs/.secrets.dev.example .envs/.secrets.dev

doctor:
	@bash scripts/doctor.sh

install:
	cd $(SVC) && uv sync --extra test

assets: vendor
	cd $(SVC)/theme/static_src && npm ci && npm run build

vendor:
	cd $(SVC) && bash scripts/fetch-vendor-js.sh

# --- Lint & Format ---

lint:
	cd $(SVC) && uv run ruff check . ../../scripts/check_docs.py

format:
	cd $(SVC) && uv run ruff format --check . ../../scripts/check_docs.py

format-fix:
	cd $(SVC) && uv run ruff format . ../../scripts/check_docs.py

docs-check:
	python3 scripts/check_docs.py

# --- Test ---

test:
	cd $(SVC) && uv run pytest -m "not integration"

test-all:
	cd $(SVC) && uv run pytest

# --- Type Check ---

typecheck:
	cd $(SVC) && uv run mypy surf/ weather/ users/ surfhub/

# --- Aggregate ---

check: lint format docs-check test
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
	@attempt=0; until curl --fail --silent http://localhost:8000/health/ >/dev/null; do \
		attempt=$$((attempt + 1)); \
		if [ $$attempt -ge 30 ]; then echo "=> Smoke test FAILED"; exit 1; fi; \
		sleep 1; \
	done
	@echo "=> Smoke test passed"
