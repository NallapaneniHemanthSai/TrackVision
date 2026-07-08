SHELL := /bin/bash
.DEFAULT_GOAL := help

BACKEND := backend
FRONTEND := frontend
VENV := $(BACKEND)/venv
PY := $(VENV)/bin

.PHONY: help install dev dev-backend dev-frontend test test-backend test-frontend \
        lint format typecheck docker-build docker-up docker-down clean

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN{FS=":.*?## "}{printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

install: ## Create backend venv + install all backend & frontend deps
	python3 -m venv $(VENV)
	$(PY)/pip install --upgrade pip
	$(PY)/pip install -r $(BACKEND)/requirements-dev.txt
	cd $(FRONTEND) && npm install

dev: ## Run backend (:8000) and frontend (:5173) together with hot reload
	@trap 'kill 0' INT TERM; \
	$(PY)/uvicorn app.main:app --reload --port 8000 --app-dir $(BACKEND) & \
	( cd $(FRONTEND) && npm run dev ) & \
	wait

dev-backend: ## Run only the backend (hot reload)
	cd $(BACKEND) && venv/bin/uvicorn app.main:app --reload --port 8000

dev-frontend: ## Run only the frontend dev server
	cd $(FRONTEND) && npm run dev

test: test-backend test-frontend ## Run all tests

test-backend: ## Run backend tests (full suite, includes model tests)
	cd $(BACKEND) && venv/bin/pytest -q

test-frontend: ## Run frontend unit tests
	cd $(FRONTEND) && npm run test

lint: ## Lint backend (ruff) and frontend (oxlint)
	cd $(BACKEND) && venv/bin/ruff check .
	cd $(FRONTEND) && npm run lint

format: ## Auto-format + fix backend imports (ruff)
	cd $(BACKEND) && venv/bin/ruff format . && venv/bin/ruff check --fix .

typecheck: ## Type-check backend (mypy) and frontend (tsc)
	cd $(BACKEND) && venv/bin/mypy
	cd $(FRONTEND) && npm run typecheck

docker-build: ## Build backend and frontend images
	docker compose build

docker-up: ## Build + start the full stack via docker compose
	docker compose up --build

docker-down: ## Stop the stack
	docker compose down

clean: ## Remove caches and build artifacts
	rm -rf $(BACKEND)/.pytest_cache $(BACKEND)/.mypy_cache $(BACKEND)/.ruff_cache $(FRONTEND)/dist
	find $(BACKEND) -type d -name __pycache__ -prune -exec rm -rf {} +
