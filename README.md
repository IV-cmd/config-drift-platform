# Config-Drift & Compliance Evidence Platform

[![CI](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/IV-cmd/config-drift-platform/actions/workflows/ci.yml?query=branch%3Amain)

Collect Kubernetes and VM facts, compare them with declared YAML, and repair a
supported Ansible finding. FastAPI saves the snapshots, drift reports, and
remediation attempts in Postgres. The evidence report ties those records to
Trivy, RBAC, NetworkPolicy, TLS expiry, and MinIO retention observations.

[Run the demo](#run-the-full-demo) · [Architecture](#architecture) ·
[Live Grafana](#live-metrics) · [Benchmark](#local-read-benchmark) ·
[Audit artifacts](#audit-artifacts)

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

### What the run looks like

Excerpt from a real run on an already-bootstrapped lab. Setup and collection
lines are omitted, and the final output path is relative to the checkout.

```text
Report 34 matched {"mismatch": [], "missing": [], "unexpected": [], "unverified": []}
Report 35 matched {"mismatch": [{"actual": "debug", "expected": "info", "key": "config.log_level", "source": "ansible", "subject": "host/vm-a"}], "missing": [], "unexpected": [], "unverified": []}
Remediation 4 succeeded. Verification run 90.
Ansible run 90 recorded facts from vm-a and vm-b
Report 36 matched {"mismatch": [], "missing": [], "unexpected": [], "unverified": []}
Evidence run 15 was ok. Reports in demo-output/run-_aqbbgn4.
```

The run took **35.0 s** with cached images and an existing kind cluster.
Report 36 used snapshot 90, and MinIO verified its cold copy before
deleting the hot copy. All five evidence collectors completed. Trivy recorded
a failing item with three critical findings against a limit of zero.

Use a trusted local lab. The demo enables the Ansible write endpoint and
uses a zero-day retention test policy. Run `make evidence-dev` afterward to
restore the defaults. Keep the generated desired-state file while the demo
control plane is running because Compose mounts it. The checked-in YAML
supplies the desired Kubernetes facts and log level. The demo captures the
other `vm-a` facts once because the kernel and package versions vary by host.

## Architecture

```mermaid
flowchart TB
    K8s["Kubernetes"] & VM["VMs over SSH"] --> Collect["Collect facts"]
    Collect --> Snapshots[("Fact snapshots")]
    Snapshots & YAML["Desired-state YAML"] --> Compare["Evaluate drift"]
    Compare --> Drift[("Drift reports")]
    Drift --> Repair["Operator-triggered Ansible repair"]
    Repair --> History[("Remediation attempts")]
    Drift & History --> Evidence["Evidence CLI"]
    Checks["Trivy, RBAC, NetworkPolicy, TLS"] --> Evidence
    MinIO[("MinIO retention receipts")] --> Evidence
    Evidence --> Reports[("Evidence runs and items")]
```

FastAPI handles collection, drift evaluation, and remediation. Postgres
stores the snapshots, drift reports, remediation attempts, and evidence.
MinIO keeps snapshot exports and migration receipts.

### Provisioning, CI, and monitoring

```mermaid
flowchart LR
    Terraform -->|State and lock| State[("MinIO state bucket")]
    Terraform -->|Provisions| Lab["Snapshot buckets and Kubernetes RBAC"]
    Jenkins -->|Reads secrets at runtime| Vault["Vault KV"]
    Jenkins -->|Tests and collection smoke| API["FastAPI"]
    Prometheus -->|Scrapes /metrics| API
    Grafana -->|Queries time series| Prometheus
```

[Terraform](infra/terraform/README.md) · [Jenkins and Vault](docs/jenkins-vault.md) ·
[Metrics and SLOs](docs/slo.md)

### Follow a repair through the code

```mermaid
sequenceDiagram
    participant Demo as make demo
    participant API as FastAPI
    participant DB as Postgres
    participant VM as Ansible inventory
    Demo->>API: Evaluate drift
    API->>DB: Save report with input snapshot IDs
    Demo->>API: Request repair for a saved finding
    API->>VM: Read both hosts for preflight
    API->>DB: Save the preflight snapshot
    alt Finding still matches the live state
        API->>VM: Set the log level on vm-a
        API->>VM: Read both hosts again
        API->>DB: Record verification snapshot and outcome
        Demo->>API: Evaluate again and check the snapshot ID
    else Finding is stale or the host cannot be verified
        API-->>Demo: Refuse the write
    end
```

| Follow | Code |
|---|---|
| Normalize facts and retain observations from completed subjects | [Collection service](control-plane/app/services/collection.py) |
| Compare only covered subjects and save the exact snapshot IDs | [Drift evaluation](control-plane/app/services/drift_evaluation.py) · [Comparator](control-plane/app/services/drift.py) |
| Allow one active remediation per host and verify the repair with a fresh read | [Remediation service](control-plane/app/services/remediation.py) |
| Record collector health independently of item verdicts | [Evidence service](control-plane/app/services/evidence_runs.py) |
| Verify the cold copy and persist receipts around hot deletion | [Retention service](control-plane/app/services/retention.py) |

The [interview writeup](docs/interview.md) and [learning log](LEARNING_LOG.md)
explain the tradeoffs behind these paths.

## Live metrics

![Live Grafana capture with a single drift mismatch spike, a completed remediation, a partial Ansible run, and API latency during the benchmark](docs/images/grafana-demo-run.png)

The **Latest drift findings** panel captured one mismatch and then zero.
**Remediation outcomes** shows the success counter increasing from 2 to 3.
After the benchmark, stopping `vm-b` produced partial Ansible run 92.
Restarting it produced successful run 94. The stat panels use rolling
seven-day queries over the lab's available history. The chart spans
07:01:35–07:03:30 UTC on 29 November 2026.
[SLO definitions and reproduction](docs/slo.md) ·
[Earlier live capture with a Postgres outage](docs/images/grafana-platform.png)

## Local read benchmark

**4,320 measured HTTP reads, all 200.** Increasing concurrency from one to
eight clients raised median mixed throughput from **378 to 396 requests/s**
(about 5%) and increased p95 latency on every route.

![Measured p95 latency by route and mixed throughput for one and eight clients](docs/images/read-benchmark.png)

Each cell is the median of the three trials' percentile estimates.

| Database-backed GET | Response size | 1 client p50 / p95 / p99 | 8 clients p50 / p95 / p99 |
|---|---:|---:|---:|
| Ansible facts (14 rows) | 2,609 B | 2.4 / 3.2 / 4.0 ms | 17.4 / 36.8 / 59.4 ms |
| Drift report (one mismatch) | 450 B | 1.8 / 2.8 / 3.2 ms | 16.2 / 32.7 / 55.2 ms |
| Evidence report (48 items) | 16,447 B | 3.2 / 4.3 / 5.3 ms | 20.2 / 43.5 / 66.0 ms |

<details>
<summary>Method and reproduction</summary>

Measured on an Ubuntu 22.04 x86-64 VM with 8 vCPUs and 31 GiB RAM using
Docker 29.9.2, one Uvicorn process, and Postgres 17.12 in Compose. The
runtime revision was [`213dda5`](https://github.com/IV-cmd/config-drift-platform/commit/213dda5).
The Python 3.12.16 client and containers shared the VM. The client warmed
up with 90 reads, then alternated 1 and 8 clients for three trials each.
Every trial sent 240 requests to each route in equal rotation. Each client
reused an HTTP connection. Timing covers the full response body and uses
nearest-rank percentiles. Throughput counts all measured responses over
each trial's wall-clock time.

Run `make demo` and use your saved verification run, mismatch report, and
evidence run IDs. The IDs below are from the published measurement.

```sh
python3.12 scripts/benchmark_reads.py \
  --collection-run 90 --drift-report 35 --evidence-run 15
```

The benchmark covers warmed, fixed-size reads over loopback. Collector and
remediation work ran before the benchmark. Dataset size, concurrent writes,
network distance, and host contention can change these numbers. Grafana's
p99 comes from a server-side histogram and a rolling window, while the
benchmark records client-side latency per request.
[Benchmark script](scripts/benchmark_reads.py) ·
[Per-trial measurements and request paths](docs/samples/read-benchmark.json)

</details>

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

## Audit artifacts

These saved reports come from the earlier fresh-clone verification run.

- [Drift report 2](docs/samples/drift.json) has one mismatch. On `vm-a`,
  expected `info` differed from observed `debug`.
- [Evidence run 1](docs/samples/evidence.md) contains both the mismatched and
  clean drift reports, remediation 1, Ansible verification run 6, and the
  hot-to-cold receipt. All five collectors completed. The Trivy item still
  failed its critical finding limit. API links inside the sample refer to the
  lab that produced it. The report includes the findings and run IDs offline.
