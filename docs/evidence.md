# Compliance evidence

An evidence run records when collection started and finished, which collectors
completed, and their normalized observations. **Run status** describes
collection health. **Item status** describes an individual check.

| Run status | Meaning |
| --- | --- |
| `ok` | Every collector completed. Findings can include failures. |
| `partial` | At least one collector completed and at least one failed. |
| `failed` | No collector completed. |

Items use `pass`, `fail`, `warn`, and `unknown`. A completed Trivy scan
with critical findings can report `fail` in an `ok` run. A failed scan
produces `unknown` coverage. Findings and gaps are stored with the run.

## Local demo

Start with the [collection prerequisites](setup.md), plus OpenSSL and Python
3.12. To include remediation evidence in a fresh lab, first run the
[M3 demo](remediation.md) against the same Compose project and database.

```sh
RETENTION_MIN_AGE_DAYS=0 make evidence-dev
make collect
read -r -p 'Successful collection run ID: ' run_id
make retention-stage RUN_ID="$run_id"
make retention RUN_ID="$run_id"
make evidence
curl -fsS http://127.0.0.1:8000/api/v1/evidence/report
curl -fSs 'http://127.0.0.1:8000/api/v1/evidence/report?format=markdown' -o evidence.md
```

Enter the ID of a successful collection printed by `make collect`. The
zero-day policy makes the newly exported run eligible
for the demo. The default policy uses 30 days from collection completion. To
refresh the scoped Kubernetes token, rerun `make evidence-dev` with the
same settings.

## What each collector measures

- **Trivy** scans the image used by the running Compose control plane. The
  report records the Docker image ID, the config digest verified against Trivy output, the scan
  time, severity counts, and the critical limit. An image with a critical count
  above the limit fails. The default limit is zero. Cluster-wide scanning is
  on the roadmap.
- **RBAC** resolves namespaced and cluster role references and reports wildcard
  verbs or resources and cluster-admin bindings. It also checks built-in
  `admin` and `edit` grants and explicit Kubernetes Secret reads granted
  to service accounts in the `default` namespace. The bootstrap
  `system:masters` cluster-admin binding is excluded. Findings include the
  binding scope, subject and matched rule.
- **NetworkPolicy** reports namespaces with zero standard policies and names
  the policies selecting each pod for ingress and egress. “A policy selects
  this pod for ingress” is a configuration observation. A traffic test is
  needed to establish whether traffic is actually blocked. The demo selects
  `evidence-demo/selected` for ingress and leaves `evidence-demo/uncovered`
  unselected in the same namespace. The report records Cilium discovery as a
  coverage gap. Cilium policy evaluation and traffic verification are on the
  roadmap.
- **TLS** checks the configured demo TLS Secret and the CA used to reach the
  Kubernetes API. The demo reader may get the named Secret only.
  Evidence stores expiry and public certificate fingerprints. For chains, the
  earliest expiry sets the status. Up to 30 days is `warn` and fewer than
  7 days is `fail`, using exact elapsed time.
- **Retention** reads receipts from MinIO. Staging exports a completed fact
  snapshot to the hot bucket. Migration copies it to the cold bucket, verifies
  the returned bytes using SHA-256, persists a verification receipt, then
  removes the hot copy and records completion. A pending receipt is a warning.
  A checksum mismatch stops before removal. An operator can retry the same run
  after restoring a valid cold copy or correcting the storage failure. This
  lifecycle applies to the exported objects. SQL history backs the existing API.

The demo stack runs MinIO on the private Compose network. `make evidence-dev`
generates local credentials in the ignored `deploy/.env.evidence` file.
Retention and evidence collection are manual commands. Scheduled collection
is on the roadmap.

Stop the demo stack with the evidence overlay included. This keeps the
Postgres and MinIO volumes available for the next run.

```sh
docker compose --env-file deploy/.env.platform -f deploy/docker-compose.yml -f deploy/collect.compose.yml \
  --env-file deploy/.env.evidence -f deploy/evidence.compose.yml down
```

## Audit history

- `GET /api/v1/evidence/runs` lists runs newest first.
- `GET /api/v1/evidence/runs/{id}` returns a saved run, its counts and items.
- `GET /api/v1/evidence/report` returns the latest run by default. Use
  `run_id` to select history and `format=markdown` to download a readable copy.

Each run captures the latest drift report, up to 20 recent remediation
attempts, and the drift reports linked by those attempts. Remediation items
link the original drift report and the fresh Ansible run used to verify the
outcome. A later collection or remediation leaves earlier reports reproducible.
