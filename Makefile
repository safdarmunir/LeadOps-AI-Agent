.PHONY: up down logs backend-shell migrate seed test lint format

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f

backend-shell:
	docker compose exec backend /bin/sh

migrate:
	docker compose exec backend alembic upgrade head

seed:
	docker compose exec backend python -m app.seed_data

test:
	docker compose run --rm backend pytest

lint:
	docker compose run --rm backend ruff check .

format:
	docker compose run --rm backend ruff format .
