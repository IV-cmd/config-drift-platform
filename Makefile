PYTHON ?= python3.12
COMPOSE = docker compose -f deploy/docker-compose.yml
COLLECT_COMPOSE = $(COMPOSE) -f deploy/collect.compose.yml

.PHONY: dev collect-dev collect test lint

dev:
	$(COMPOSE) up --build --detach --wait

collect-dev:
	./scripts/collect-dev.sh

collect:
	$(COLLECT_COMPOSE) exec -T control-plane python -m alembic upgrade head
	$(COLLECT_COMPOSE) exec -T control-plane python - < scripts/collect.py

test:
	cd control-plane && $(PYTHON) -m pytest

lint:
	cd control-plane && $(PYTHON) -m ruff check app migrations tests ../scripts/collect.py
	cd control-plane && $(PYTHON) -m ruff format --check app migrations tests ../scripts/collect.py
	cd control-plane && $(PYTHON) -m mypy app
