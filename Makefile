.PHONY: install dev dev-backend dev-frontend build run test test-backend test-frontend lint format migration

install:  ## Install all dependencies
	cd backend && uv sync
	cd frontend && npm ci

dev:  ## Run both parts with auto-reload: http://localhost:5173
	$(MAKE) -j2 dev-backend dev-frontend

dev-backend:
	cd backend && uv run pps-access-manager --reload

dev-frontend:
	cd frontend && npm run dev

build:  ## Build the frontend, which the backend then serves
	cd frontend && npm run build

run: build  ## Run like in production: http://localhost:8000
	cd backend && uv run pps-access-manager

test:  ## Run all tests, both parts at the same time
	$(MAKE) -j2 test-backend test-frontend

test-backend:
	cd backend && uv run pytest

test-frontend:
	cd frontend && npm run typecheck && npm test

lint:
	cd backend && uv run ruff check . && uv run ruff format --check .
	cd frontend && npm run lint

format:
	cd backend && uv run ruff check --fix . && uv run ruff format .
	cd frontend && npm run format

migration:  ## After changing models.py: make migration name="add something"
	cd backend && uv run alembic upgrade head && uv run alembic revision --autogenerate -m "$(name)"
