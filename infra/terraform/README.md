# Terraform on MinIO

Terraform 1.14, Docker Compose v2, kind and kubectl are required. The backend uses
the existing MinIO development service over loopback. Use a fresh lab or import
existing objects before applying.

```sh
./scripts/bootstrap-kind.sh
make tf-init
make tf-plan
make tf-apply
make evidence-dev EVIDENCE_MANAGED_RBAC=1
bash scripts/terraform.sh plan -detailed-exitcode
```

`tf-init` starts MinIO and bootstraps the versioned `terraform-state` bucket.
Terraform needs that bucket before it can initialize the backend. Apply owns
`snapshots-hot`, `snapshots-cold`, the evidence namespace and its reader RBAC.
With `EVIDENCE_MANAGED_RBAC=1`, the demo setup installs only its fixtures and
requests a short-lived token for the existing reader. Keep the state bucket and
the MinIO volume intact. The final plan returns 0 for an unchanged environment,
2 for a proposed change and 1 for an error.

The wrapper reads ignored, generated MinIO credentials and gives them to the
backend and provider through environment variables. State lives at
`terraform-state/config-drift/terraform.tfstate`. The root MinIO credentials
serve both paths in the local lab. The state data has its own bucket.

## Adopt an existing M4 lab

Import only objects that already exist, using `bash scripts/terraform.sh import`.
Each line pairs a Terraform address with the ID accepted by the provider.

| Address | ID |
|---|---|
| `minio_s3_bucket.snapshots["snapshots-hot"]` | `snapshots-hot` |
| `minio_s3_bucket.snapshots["snapshots-cold"]` | `snapshots-cold` |
| `kubernetes_manifest.evidence_namespace` | `apiVersion=v1,kind=Namespace,name=evidence-demo` |
| `kubernetes_manifest.evidence_access["ServiceAccount/evidence-reader"]` | `apiVersion=v1,kind=ServiceAccount,namespace=evidence-demo,name=evidence-reader` |
| `kubernetes_manifest.evidence_access["ClusterRole/config-drift-evidence-reader"]` | `apiVersion=rbac.authorization.k8s.io/v1,kind=ClusterRole,name=config-drift-evidence-reader` |
| `kubernetes_manifest.evidence_access["ClusterRoleBinding/config-drift-evidence-reader"]` | `apiVersion=rbac.authorization.k8s.io/v1,kind=ClusterRoleBinding,name=config-drift-evidence-reader` |
| `kubernetes_manifest.evidence_access["Role/evidence-tls-reader"]` | `apiVersion=rbac.authorization.k8s.io/v1,kind=Role,namespace=evidence-demo,name=evidence-tls-reader` |
| `kubernetes_manifest.evidence_access["RoleBinding/evidence-tls-reader"]` | `apiVersion=rbac.authorization.k8s.io/v1,kind=RoleBinding,namespace=evidence-demo,name=evidence-tls-reader` |

For example:

```sh
bash scripts/terraform.sh import 'minio_s3_bucket.snapshots["snapshots-hot"]' snapshots-hot
```

Review the import plan before applying. Existing evidence fixtures and object
contents persist during adoption. For a previously initialized Postgres volume,
first follow the [password migration](../../docs/setup.md#upgrade-an-existing-lab).

## Reproduce lock contention

1. In a lab with a pending plan, run `make tf-apply` and leave it at the approval prompt.
2. In a second terminal run
   `bash scripts/terraform.sh apply -lock-timeout=3s -auto-approve` while the first
   is still waiting. Expect a lock acquisition error.
3. Retry with `-lock-timeout=60s`. Approve the first apply while the retry waits.
   The retry should acquire the lock, refresh state and report no changes.
4. Run `bash scripts/terraform.sh plan -detailed-exitcode` and check for exit 0.

Terraform's S3 backend conditionally creates
`config-drift/terraform.tfstate.tflock` on the same bucket using
`If-None-Match: *`. Default lock contention fails immediately. A nonzero
`-lock-timeout` lets Terraform retry. The lock applies to cooperating clients
on the same state key. Out-of-band writes, manual lock deletion, other state
keys and loss of this single MinIO instance are outside that guarantee. S3
Object Lock is an object-retention feature with a different purpose. This
test covers the pinned MinIO Community release in the lab. AWS S3, clustered
MinIO and outage recovery require their own verification.

In the lab, the lock object was visible while the first apply waited at the
approval prompt. MinIO returned `PreconditionFailed` to the second process
until its three-second timeout elapsed. A retry with 60 seconds waited and
completed after the first apply released the lock. Both snapshot buckets
were provisioned on empty MinIO storage in a separate run. A final plan
returned exit 0 against the versioned remote state.

[Terraform S3 backend](https://developer.hashicorp.com/terraform/language/backend/s3) ·
[AWS conditional write semantics](https://docs.aws.amazon.com/AmazonS3/latest/userguide/conditional-writes.html)
