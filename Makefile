PYTHON ?= python3.12
COMPOSE = docker compose --env-file deploy/.env.platform -f deploy/docker-compose.yml
COLLECT_COMPOSE = $(COMPOSE) -f deploy/collect.compose.yml

.PHONY: dev collect-dev collect migrate drift drift-smoke test lint

dev:
	@bash scripts/platform-env.sh
	$(COMPOSE) up --build --detach --wait

collect-dev:
	./scripts/collect-dev.sh

collect: migrate
	$(COLLECT_COMPOSE) exec -T control-plane python - < scripts/collect.py

migrate:
	@$(COLLECT_COMPOSE) exec -T control-plane python -m alembic upgrade head

drift: migrate
	@curl -fsS -X POST http://127.0.0.1:8000/api/v1/drift/evaluate
	@printf '\n'

drift-smoke: collect-dev
	$(PYTHON) scripts/drift_smoke.py

.PHONY: demo
demo:
	$(PYTHON) scripts/demo.py

test:
	cd control-plane && $(PYTHON) -m pytest

lint:
	cd control-plane && $(PYTHON) -m ruff check app migrations tests ../scripts
	cd control-plane && $(PYTHON) -m ruff format --check app migrations tests ../scripts
	cd control-plane && $(PYTHON) -m mypy app

.PHONY: remediate
FINDING_KIND ?= mismatch
remediate: export REPORT_ID := $(REPORT_ID)
remediate: export FINDING_KIND := $(FINDING_KIND)
remediate: migrate
	@$(PYTHON) scripts/remediate.py

.PHONY: evidence-dev evidence retention-stage retention
EVIDENCE_COMPOSE = $(COLLECT_COMPOSE) --env-file deploy/.env.evidence -f deploy/evidence.compose.yml

evidence-dev:
	bash scripts/evidence-dev.sh

evidence: migrate
	@command -v "$(PYTHON)" >/dev/null || { printf '%s\n' 'Use Python 3.12 or set PYTHON to the venv interpreter.' >&2; exit 1; }
	@$(PYTHON) control-plane/app/collectors/trivy.py \
		"$$($(EVIDENCE_COMPOSE) ps -q control-plane)" | \
		$(EVIDENCE_COMPOSE) exec -T control-plane python -m app.evidence_cli

retention-stage retention: export RUN_ID := $(RUN_ID)
retention-stage: migrate
	@$(EVIDENCE_COMPOSE) exec -T control-plane python -m app.retention_cli --stage "$$RUN_ID"

retention: migrate
	@$(EVIDENCE_COMPOSE) exec -T control-plane python -m app.retention_cli "$$RUN_ID"

.PHONY: tf-init tf-plan tf-apply
tf-init:
	bash scripts/terraform.sh init

tf-plan:
	bash scripts/terraform.sh plan

tf-apply:
	bash scripts/terraform.sh apply

.PHONY: ci-dev
ci-dev:
	bash scripts/ci-dev.sh

.PHONY: observability
observability:
	$(COMPOSE) -f deploy/observability.compose.yml up -d --no-deps prometheus grafana
