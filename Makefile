.PHONY: install dev-api dev-worker dev-dashboard migrate seed test lint docker-up docker-down tf-plan

ifeq ($(OS),Windows_NT)
PYTHON ?= .venv/Scripts/python.exe
PYTEST ?= .venv/Scripts/pytest.exe
else
PYTHON ?= $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; else echo python3; fi)
PYTEST ?= $(shell if [ -x .venv/bin/pytest ]; then echo .venv/bin/pytest; else echo pytest; fi)
endif

install:
	$(PYTHON) -m pip install -e ".[dev]"

dev-api:
	$(PYTHON) -m uvicorn apps.api.main:app --reload --host 0.0.0.0 --port 8000

dev-worker:
	$(PYTHON) -m research_engine.orchestration.worker

dev-dashboard:
	cd apps/dashboard && npm run dev

migrate:
	$(PYTHON) -m alembic upgrade head

seed:
	$(PYTHON) -m research_engine.cli seed

test:
	$(PYTEST) -v

lint:
	$(PYTHON) -m ruff check .

docker-up:
	docker compose up -d --build

docker-down:
	docker compose down

tf-plan:
	cd infrastructure/terraform/environments/prod && terraform init && terraform plan -out=tfplan
