# Config-Drift & Compliance Evidence Platform

[![CI](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml?query=branch%3Amain)

The FastAPI control plane collects observed Kubernetes and VM facts with the Kubernetes API and Ansible, then stores them as point-in-time snapshots in Postgres. Future milestones will compare those snapshots with Terraform and Ansible desired state, remediate drift, and collect compliance evidence.

## Architecture

FastAPI and Postgres run in Docker Compose. Running Python directly defaults to a local SQLite file. The collection stack extends Compose with two SSH targets and connects the control plane to kind's Docker network. The architecture diagram is planned for M6.

## Quickstart

Install Docker with the Compose v2 plugin, Make, and curl. From a fresh clone:

```sh
git clone https://github.com/IV-cmd/config-drift-platform.git
cd config-drift-platform
make dev
curl -fsS http://localhost:8000/healthz
curl -fsS http://localhost:8000/readyz
```

Both requests return `{"status":"ok"}` when Compose is ready. `/healthz` checks that the API responds. `/readyz` runs `SELECT 1` and returns HTTP 503 when the database is unavailable. Compose uses local development credentials and publishes only the API on `127.0.0.1:8000`.

Stop the services with `docker compose -f deploy/docker-compose.yml down`.

## Collect facts locally

Install [kind v0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0), then run:

```sh
make collect-dev
make collect
curl -fsS http://localhost:8000/api/v1/runs
curl -fsS 'http://localhost:8000/api/v1/facts?source=ansible&subject=host/vm-a'
```

See the [collection setup](docs/setup.md) for failure verification and the
[fact contract](docs/facts.md) for the stored keys.

## Local Python checks

Use Python 3.12.16 from `.python-version`.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r control-plane/requirements-dev.txt
make test
make lint
```

Set `TEST_DATABASE_URL` to an isolated Postgres database to include the
transaction rollback test. CI supplies this database.

Run the API directly with `cd control-plane && python -m app`. Set `DATABASE_URL` to override `sqlite:///./control-plane.db` or `LOG_LEVEL` to change the default `INFO` level. Logs are JSON on stderr.

## Local Kubernetes

Install [kind v0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0) and [kubectl](https://kubernetes.io/docs/tasks/tools/). With Docker running:

```sh
./scripts/bootstrap-kind.sh
kubectl --context kind-config-drift get nodes
```

The script creates one Kubernetes v1.36.4 node. Remove it with `kind delete cluster --name config-drift`.

## Roadmap / not yet done

- Scheduled collection
- Drift detection against Terraform and Ansible desired state
- Ansible remediation
- Evidence collectors for Trivy, RBAC, Cilium policies, certificate expiry, and retention-tier migrations
- Terraform remote state on MinIO with locking
- Jenkins CI and Vault-managed secrets
- SLOs in Prometheus and Grafana
