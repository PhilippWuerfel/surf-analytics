.PHONY: install lint format format-fix test test-all check ci up down logs smoke

SVC := services/surfhub

# --- Install ---

install:
	cd $(SVC) && uv sync --extra test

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

smoke: up
	@echo "Waiting for surfhub..."
	@docker compose exec surfhub python -c "print('OK')" \
		&& echo "\n=> Smoke test passed" \
		|| (echo "\n=> Smoke test FAILED" && exit 1)
