.PHONY: install vendor lint format format-fix test test-all test-js check ci typecheck up down logs migrate smoke

SVC := services/surfhub

# --- Install ---

install:
	cd $(SVC) && uv sync --extra test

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
	cd $(SVC) && uv run pytest -m "not integration"

test-all:
	cd $(SVC) && uv run pytest

test-js:
	cd $(SVC)/theme/static_src && node --test tests/*.test.mjs

# --- Type Check ---

typecheck:
	cd $(SVC) && uv run mypy surf/ weather/ users/ surfhub/

# --- Aggregate ---

check: lint format test test-js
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
	@docker compose exec surfhub python -c "print('OK')" \
		&& echo "\n=> Smoke test passed" \
		|| (echo "\n=> Smoke test FAILED" && exit 1)
