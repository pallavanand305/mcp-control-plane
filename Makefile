.PHONY: test lint typecheck dashboard-typecheck dashboard-build migrate up down

test:
	set -e
	PYTHONPATH=gateway python -m pytest

lint:
	python -m ruff check gateway/app gateway/tests

format:
	python -m ruff format gateway/app gateway/tests

typecheck:
	PYTHONPATH=gateway python -m mypy gateway/app

dashboard-typecheck:
	cd dashboard && npm run typecheck

dashboard-build:
	cd dashboard && npm run build

migrate:
	cd gateway && alembic upgrade head

up:
	docker compose up --build -d

down:
	docker compose down
