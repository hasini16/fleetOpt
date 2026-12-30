.PHONY: up down migrate seed test lint bench frontend-dev frontend-build

up:
	docker compose up --build

down:
	docker compose down -v

migrate:
	cd backend && alembic upgrade head

seed:
	cd backend && python -m scripts.seed_sample_network

test:
	cd backend && pytest -v

lint:
	cd backend && ruff check app tests scripts && mypy app

bench:
	python benchmarks/bench_solvers.py

frontend-dev:
	cd frontend && npm run dev

frontend-build:
	cd frontend && npm run build
