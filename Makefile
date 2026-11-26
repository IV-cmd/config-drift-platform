PYTHON ?= python3.12
COMPOSE = docker compose -f deploy/docker-compose.yml

.PHONY: dev test lint

dev:
	$(COMPOSE) up --build --detach --wait

test:
	cd control-plane && $(PYTHON) -m pytest

lint:
	cd control-plane && $(PYTHON) -m ruff check app migrations tests
	cd control-plane && $(PYTHON) -m ruff format --check app migrations tests
	cd control-plane && $(PYTHON) -m mypy app
