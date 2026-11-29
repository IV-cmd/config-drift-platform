# Config-Drift & Compliance Evidence Platform

[![CI](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml?query=branch%3Amain)

The FastAPI control plane collects Kubernetes and VM facts through the Kubernetes API and Ansible. It stores observations in Postgres and compares them with a desired-state YAML manifest. Each evaluation records its findings and the collection runs it used.

## Architecture

```mermaid
flowchart LR
    Kind["kind / Kubernetes"] --> Collect["FastAPI fact collection"]
    VMs["SSH targets via Ansible"] --> Collect
    Collect --> DB[("Postgres facts and run history")]
    DB --> Compare["Drift comparator"]
    Desired["Desired-state YAML"] --> Compare
    Compare --> Reports["Saved drift reports"]
    Reports --> Repair["Operator-triggered remediation"]
    Repair --> VMs
    Repair --> Collect
    Repair --> DB
    Reports --> Evidence["Evidence CLI and audit reports"]
    DB --> Evidence
    Kind --> Evidence
    Trivy["Trivy image scan"] --> Evidence
    MinIO[("MinIO hot / cold snapshot buckets")] --> Evidence
    DB -->|Snapshot exports| MinIO
    TF["Terraform"] -->|Provision buckets| MinIO
    TF -->|Provision evidence RBAC| Kind
    TF --> State[("MinIO state and lock")]
    Vault["Vault KV"] -->|Runtime secret reads| Jenkins["Jenkins CI"]
    Jenkins -->|Collection smoke| Collect
    DB --> Metrics["FastAPI /metrics"]
    Metrics -->|Scrape| Prom["Prometheus"]
    Prom -->|PromQL| Grafana["Grafana SLO dashboard"]
```

## Quickstart

Install Docker with the Compose v2 plugin, Make, curl, OpenSSL, Python 3.12,
[kind v0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0),
[kubectl](https://kubernetes.io/docs/tasks/tools/) and Terraform 1.14.
From a fresh clone:

```sh
git clone https://github.com/IV-cmd/config-drift-platform.git
cd config-drift-platform
make dev
curl -fsS http://localhost:8000/healthz
curl -fsS http://localhost:8000/readyz
./scripts/bootstrap-kind.sh
make tf-init
make tf-apply
make evidence-dev EVIDENCE_MANAGED_RBAC=1
make collect
make drift
make evidence
make observability
```

Both health requests return `{"status":"ok"}` when Compose is ready. Readiness includes a database check. The API listens on `127.0.0.1:8000`. Generated lab credentials live in ignored local files.

The [Terraform guide](infra/terraform/README.md) covers adopting an existing
lab and reproducing lock contention. The [evidence demo](docs/evidence.md)
covers JSON and Markdown reports. Run `make ci-dev EVIDENCE_MANAGED_RBAC=1` and
follow the [Jenkins setup](docs/jenkins-vault.md) to exercise the local pipeline.
Open [Grafana](http://127.0.0.1:3000/d/config-drift-platform) for the two
[platform SLOs](docs/slo.md).

![Grafana dashboard showing both SLO indicators and platform metrics during a live fault injection run](docs/images/grafana-platform.png)

The screenshot records a short lab run with a stopped SSH target and a
database outage. Each SLO query uses the observed portion of its rolling
seven-day window.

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

## Verification and limits

| Tested in the lab | Boundary |
|---|---|
| Terraform creates both MinIO snapshot buckets. Remote state is stored in MinIO, a competing apply receives a precondition failure, and a retry proceeds after release. | One pinned MinIO Community instance. AWS S3 and clustered backend behavior are outside the test. |
| One Jenkins controller runs the checks with Vault runtime reads and a live collection smoke. | Vault uses volatile dev storage and the controller uses the local Docker socket. |
| Prometheus scrapes real outcomes and Grafana queries the provisioned SLIs. | The demo covers the observed traffic window. Seven-day compliance requires seven days of observations. |
| Collection, comparison, remediation and evidence run against the lab at their normal entry points. | Collection is pulled on demand. Kubernetes traffic enforcement and continuous remediation are outside the lab proof. |

## Roadmap

- Scheduled collection
- Normalize Terraform and Ansible desired state into the drift manifest
- Scheduled evidence collection, cluster-wide Trivy scanning, and Cilium policy coverage
- GitOps remediation and OSCAL export
- Cloud state backend, production Vault, distributed Jenkins, and an HA control plane
- Alertmanager integration for SLO alerts
