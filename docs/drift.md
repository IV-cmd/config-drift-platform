# Drift evaluation

The desired-state YAML manifest is the canonical normalized form for expected
facts. Each entry contains a `source`, `subject`, `key` and JSON-compatible
`value`. Use the same subjects, keys and value types as the
[fact contract](facts.md). Keep one entry per `(source, subject, key)`.
Translating real Terraform or Ansible output into this form is on the roadmap.

The [checked-in manifest](../deploy/desired-state.yml) manages the drift demo
Deployment created by `make collect-dev`. For an Ansible baseline, declare
each managed host's facts, including the kernel and installed package versions
expected on that host. The Compose stand-ins report the Docker host's kernel.
Mount a reviewed manifest with
`DRIFT_MANIFEST=/absolute/path/desired-state.yml make collect-dev`. For a
control plane started outside Compose, set `DESIRED_STATE_MANIFEST` to a path
it can read.

## Findings and source coverage

Values compare as exact canonical JSON strings with sorted object keys and
consistent separators. JSON value types and array order matter. For example, the
number `2` and the string `"2"` differ. Version ordering, set comparison and
numeric tolerances are roadmap items.

| Finding | When it appears |
| --- | --- |
| `missing` | A declared key or subject is absent from a verified snapshot. |
| `mismatch` | A collected key has a different value. The entry shows both expected and actual. |
| `unexpected` | A collected key is undeclared on a subject the manifest manages for that source. |
| `unverified` | Collection did not verify a managed subject. The entry names its source and subject. |

Evaluation checks the newest run for each source by run ID.

- An `ok` run supplies the complete snapshot for that source.
- A `partial` run supplies observations only for the recorded completed
  subjects. An older partial run without coverage leaves all managed subjects
  unverified.
- A `failed` run or a source with no run leaves all its managed subjects
  unverified. The `sources` section records the latest attempt and failure
  reason, when available.

The report identifies the exact run used for each source in `snapshot_id`.
When no snapshot was used it is `null`. Read the unverified count and source
statuses when interpreting zero drift findings.

## Evaluate and read reports

```sh
make collect-dev
make collect
make drift
curl -fsS http://localhost:8000/api/v1/drift/reports
curl -fsS http://localhost:8000/api/v1/drift/reports/1
```

`make drift` applies migrations and calls `POST /api/v1/drift/evaluate`.
The API reads the manifest, loads observations from Postgres, and stores a new
report with a UTC timestamp, source details, counts and full findings. It
returns HTTP 201. An unavailable or invalid manifest returns HTTP 503 before
an evaluation is saved. History lists newest reports first via `limit` and
`offset`. Fetch a report by its ID for the full findings.

To reproduce a replica mismatch in kind, run:

```sh
kubectl --context kind-config-drift scale deployment/drift-demo --replicas=3
make collect
make drift
kubectl --context kind-config-drift scale deployment/drift-demo --replicas=2
make collect
make drift
```

The first evaluation reports `deployment/default/drift-demo` at `replicas`
with an expected value of 2 and an actual value of 3. The final evaluation
should have zero findings for the demo Deployment.
