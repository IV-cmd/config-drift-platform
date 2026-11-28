# Config-Drift & Compliance Evidence Platform

[![CI](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml?query=branch%3Amain)

The FastAPI control plane collects Kubernetes and VM facts through the Kubernetes API and Ansible. It stores observations in Postgres and compares them with a desired-state YAML manifest. Each evaluation records its findings and the collection runs it used.

## Architecture

FastAPI and Postgres run in Docker Compose. Running Python directly defaults to a local SQLite file. The collection stack extends Compose with two SSH targets and connects the control plane to kind's Docker network. The architecture diagram is planned for M6.

The optional evidence stack adds MinIO for snapshot exports. Five collectors
normalize the Trivy, RBAC, NetworkPolicy, TLS, and retention signals into
stored runs. Audit reports include links to drift detections and remediation
outcomes. See the [local evidence demo](docs/evidence.md).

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

Install [kind v0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0)
and [kubectl](https://kubernetes.io/docs/tasks/tools/), then run:

```sh
make collect-dev
make collect
curl -fsS http://localhost:8000/api/v1/runs
curl -fsS 'http://localhost:8000/api/v1/facts?source=ansible&subject=host/vm-a'
```

See the [collection setup](docs/setup.md) for failure verification and the
[fact contract](docs/facts.md) for the stored keys.

## Detect drift locally

After collecting, `make drift` evaluates the checked-in baseline for the kind
demo Deployment. A matching baseline returns zero findings. To reproduce the
replica mismatch:

```sh
kubectl --context kind-config-drift scale deployment/drift-demo --replicas=3
make collect
make drift
```

The live evaluation returned this finding in `report.mismatch`.

```json
{
  "source": "k8s",
  "subject": "deployment/default/drift-demo",
  "key": "replicas",
  "expected": 2,
  "actual": 3
}
```

Scale back to two replicas and run `make collect` and `make drift` again to
verify a clean report. List history with
`curl -fsS http://localhost:8000/api/v1/drift/reports`. See
[drift evaluation](docs/drift.md) for partial collection behavior, custom
manifests and fetching a report by ID.

## Remediate VM drift locally

The [M3 remediation demo](docs/remediation.md) selects a saved Ansible drift
finding for `vm-a`, restores the desired log level, and records the result
with fresh collection evidence before and after the write.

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

`make drift-smoke` exercises the live kind, Compose, and Postgres flow.
It checks a clean baseline, scales the demo to three replicas, asserts the
exact mismatch, restores two replicas, and checks for a clean report again.
GitHub Actions runs this in a separate job.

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
- Normalize Terraform and Ansible desired state into the drift manifest
- Scheduled evidence collection, cluster-wide Trivy scanning, and Cilium policy coverage
- Terraform remote state on MinIO with locking
- Jenkins CI and Vault-managed secrets
- SLOs in Prometheus and Grafana
