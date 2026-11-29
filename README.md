# Config-Drift & Compliance Evidence Platform

[![CI](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml?query=branch%3Amain)

Collect Kubernetes and VM facts, compare them with declared YAML, and repair a
supported Ansible finding. FastAPI saves the snapshots, drift reports, and
remediation attempts in Postgres. The evidence report ties those records to
Trivy, RBAC, NetworkPolicy, TLS expiry, and MinIO retention observations.

Read about the design decisions behind evidence, remediation, and snapshot
history in the [interview writeup](docs/interview.md).

## Run the full demo

Install Docker with Compose v2, Make, Bash, curl, OpenSSL, Python 3.12,
[kind v0.33.0](https://kind.sigs.k8s.io/docs/user/quick-start/), and
[kubectl](https://kubernetes.io/docs/tasks/tools/). The first run needs network
access for images, package downloads, and Trivy's vulnerability database.

```sh
git clone https://github.com/IV-cmd/config-drift-platform.git
cd config-drift-platform
make demo
```

The demo creates the kind fixtures and starts the Compose control plane,
Postgres, MinIO, and two Debian SSH targets. It verifies a clean baseline,
sets `vm-a` to `debug`, checks for exactly one `config.log_level` mismatch,
and calls the Ansible remediation endpoint with that finding. It checks the
next report against the exact post-action collection run. It then migrates
that snapshot export to cold storage and writes the drift and evidence
reports under `demo-output/run-*/`.

Use a trusted local lab. The demo enables the Ansible write endpoint and
uses a zero-day retention test policy. Run `make evidence-dev` afterward to
restore the defaults. Keep the generated desired-state file while the demo
control plane is running because Compose mounts it. The checked-in YAML
supplies the desired Kubernetes facts and log level. The demo captures the
other `vm-a` facts once because the kernel and package versions vary by host.

## Architecture

```mermaid
flowchart LR
    Kind["Kubernetes"] --> Collect["FastAPI fact collection"]
    VMs["SSH targets via Ansible"] --> Collect
    Collect --> DB[("Postgres snapshots and history")]
    DB --> Compare["Drift comparator"]
    Desired["Desired-state YAML"] --> Compare
    Compare --> Reports["Saved drift reports"]
    Reports --> Repair["Operator-triggered remediation"]
    Repair --> VMs
    Repair -->|Preflight and verification| Collect
    Repair -->|Audit record| DB
    Reports --> Evidence["Evidence CLI and audit reports"]
    DB --> Evidence
    Kind -->|RBAC, policy and TLS| Evidence
    Trivy["Trivy image scan"] --> Evidence
    DB -->|Snapshot exports| MinIO[("MinIO hot and cold buckets")]
    MinIO -->|Retention receipts| Evidence
    Terraform["Terraform"] -->|Snapshot buckets| MinIO
    Terraform -->|Evidence RBAC| Kind
    Terraform --> State[("MinIO state and lock")]
    Vault["Vault KV"] -->|Runtime secret reads| Jenkins["Jenkins CI"]
    Jenkins -->|Collection smoke| Collect
    DB --> Metrics["FastAPI /metrics"]
    Metrics -->|Scrape| Prometheus["Prometheus"]
    Prometheus --> Grafana["Grafana SLO dashboard"]
```

## Three run modes

### Dev Compose

```sh
make dev
curl -fsS http://127.0.0.1:8000/readyz
```

For individual operations after the demo, use `make collect`, `make drift`,
or `make evidence`. To start that stack without the scripted drift injection,
run `make evidence-dev` first. See the [collection setup](docs/setup.md),
[remediation procedure](docs/remediation.md), and [evidence guide](docs/evidence.md).

```sh
make observability
```

Open the [Grafana dashboard](http://127.0.0.1:3000/d/config-drift-platform)
for the [collection and API SLOs](docs/slo.md).

### Control plane inside kind

Install Helm 3.19.5. The lab chart deploys one API replica, a Postgres
instance with a PVC, a migration init container, and read permissions for
in-cluster fact collection. Use Compose for the full Ansible and evidence flow.

```sh
if ! kind get clusters | grep -Fxq config-drift; then
  ./scripts/bootstrap-kind.sh
fi
docker build -t config-drift-control-plane:kind control-plane
kind load docker-image config-drift-control-plane:kind --name config-drift
(
  set -e
  umask 077
  password_file=$(mktemp)
  trap 'rm -f "$password_file"' EXIT
  openssl rand -hex 24 | tr -d '\n' > "$password_file"
  helm install config-drift deploy/chart --kube-context kind-config-drift \
    --namespace config-drift-system --create-namespace \
    --set-file "postgresPassword=$password_file" --wait --timeout 3m
)
kubectl --context kind-config-drift -n config-drift-system \
  port-forward service/config-drift-control-plane 18000:8000
```

In a second terminal:

```sh
curl -fsS http://127.0.0.1:18000/readyz
curl -fsS -X POST http://127.0.0.1:18000/api/v1/collect/k8s
```

### CI

GitHub Actions runs Ruff, strict mypy, pytest with Postgres, the Docker
build, the live Kubernetes clean → replica mismatch → clean smoke, and
Helm lint and render. CodeQL runs in its own workflow. Local equivalents
for the Python checks and the smoke:

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r control-plane/requirements-dev.txt
make lint test PYTHON="$PWD/.venv/bin/python"
make drift-smoke PYTHON="$PWD/.venv/bin/python"
```

Set `TEST_DATABASE_URL` to an isolated Postgres database to include the
database rollback test. For the Jenkins/Vault job, run `make ci-dev` and
follow the [Jenkins job setup](docs/jenkins-vault.md). Enable `LIVE_SMOKE`
when starting the Jenkins build to verify its MinIO and SSH access.

## Verified vs. claimed

| Verified in the lab | Scope and limits |
|---|---|
| The full demo evaluated a clean baseline, detected one `vm-a` mismatch, repaired it with Ansible, and verified a clean report using fresh facts. | Collection is pull-based. Remediation is explicitly triggered and limited to the supported Ansible setting. A Kubernetes GitOps remediation loop is on the roadmap. |
| The evidence CLI saved an audit report with all five collectors completed and linked the drift and remediation records. | NetworkPolicy coverage comes from selector analysis. Traffic enforcement and Cilium policy checks remain unverified. |
| Terraform stored state in MinIO. A concurrent apply received `PreconditionFailed` and a retry proceeded after lock release. [Reproduce the lock test](infra/terraform/README.md#reproduce-lock-contention). | The test covered cooperating clients on one state key on the pinned single-instance MinIO build. AWS S3 and clustered MinIO remain untested. |
| Jenkins build #2 failed when Vault denied access. Build #3 fetched secrets from Vault at runtime and passed the checks and live smoke. | The lab runs one Jenkins controller and volatile dev-mode Vault. Production Vault remains untested. |
| The Helm release reached readiness and saved Kubernetes facts using its in-cluster service account. | Both run modes have a single control plane and a single Postgres instance. HA and multi-tenancy remain untested. |
| Prometheus scraped outcomes and Grafana showed the two SLO queries during a short lab run. | The screenshot captures the observed traffic window. Seven-day compliance requires seven days of observations. |

## Roadmap

- GitOps remediation using Argo CD or Flux.
- Continuous fact and evidence collection.
- Cilium network-policy checks and live traffic verification.
- Production Vault, a real AWS S3 state backend, and HA.
- Multi-tenant isolation and access controls.
- Terraform and Ansible desired-state import, OSCAL export, and Alertmanager.

## Live samples

- [Drift report 2](docs/samples/drift.json) has one mismatch. On `vm-a`,
  expected `info` differed from observed `debug`.
- [Evidence run 1](docs/samples/evidence.md) contains both the mismatched and
  clean drift reports, remediation 1, Ansible verification run 6, and the
  hot-to-cold receipt. All five collectors completed. The Trivy item still
  failed its critical finding limit. API links inside the sample refer to the
  lab that produced it. The report includes the findings and run IDs offline.

![Grafana SLO panels during a short lab run with an SSH target and Postgres outage](docs/images/grafana-platform.png)
