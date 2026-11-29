# Run local collection

Install Docker with the Compose plugin, Make, Bash, curl, [kubectl](https://kubernetes.io/docs/tasks/tools/), and
[kind v0.33.0](https://github.com/kubernetes-sigs/kind/releases/tag/v0.33.0).

```sh
make collect-dev
make collect
curl -fsS 'http://localhost:8000/api/v1/facts?source=k8s&subject=cluster'
curl -fsS 'http://localhost:8000/api/v1/facts?source=ansible&subject=host/vm-a'
curl -fsS http://localhost:8000/api/v1/runs
```

`make collect-dev` starts the kind cluster if needed, applies the drift demo
Deployment, and brings up Compose with
Postgres and two Debian SSH targets. It puts kind's internal kubeconfig and an
SSH key in the control-plane container's home. It installs the public key on
both targets and pins their SSH host keys. The SSH targets run on the Compose
network. Their kernel fact comes from the Docker host.

`make collect` applies Alembic migrations to Postgres and sends a synchronous
`POST /api/v1/collect/{source}` for both `k8s` and `ansible`. A recorded run
returns HTTP 201 with its status and any error. The command attempts both
sources and exits nonzero unless both runs report `ok`.

Get facts by `source`, exact `subject`, or `collection_run_id`. The fact and run
lists return newest IDs first and accept `limit` (default 100, maximum 500) and
`offset`. See [the fact contract](facts.md) for keys and run outcomes.

## Verify an unreachable host

```sh
docker compose --env-file deploy/.env.platform -f deploy/docker-compose.yml -f deploy/collect.compose.yml stop vm-b
curl -fsS -X POST http://localhost:8000/api/v1/collect/ansible
docker compose --env-file deploy/.env.platform -f deploy/docker-compose.yml -f deploy/collect.compose.yml start vm-b
```

Look for a `partial` run naming `vm-b`. Query the returned ID with
`GET /api/v1/facts?collection_run_id=<id>` and expect an empty list. The facts
API serves complete snapshots. The run keeps observations from completed hosts
for drift evaluation.

## Use other targets

Set `KUBECONFIG` to the kubeconfig path accessible to FastAPI. When the variable
is unset, the client tries in-cluster configuration. The Kubernetes identity
needs permission to list deployments, services, namespaces, and nodes.

For Ansible, set `ANSIBLE_PLAYBOOK` and `ANSIBLE_INVENTORY` to paths accessible
to FastAPI. The bundled playbook expects the targets to support Ansible's
`setup`, `package_facts`, and `getent` modules. Configure SSH credentials and
trusted host keys for the control-plane user.

Stop the collection stack with
`docker compose --env-file deploy/.env.platform -f deploy/docker-compose.yml -f deploy/collect.compose.yml down`.

## Upgrade an existing lab

An existing Postgres volume retains the password set when it was initialized.
For a running M0–M4 lab, update the role over the local database socket before
restarting the control plane with its generated credential. This preserves the
fact, drift, remediation and evidence history.

```sh
bash scripts/platform-env.sh
source deploy/.env.platform
printf "ALTER ROLE postgres PASSWORD '%s';\\n" "$POSTGRES_PASSWORD" |
  docker exec -i -u postgres config-drift-platform-postgres-1 \
    psql --no-psqlrc -U postgres -d postgres -v ON_ERROR_STOP=1
make evidence-dev
```
Remove the local cluster with `kind delete cluster --name config-drift`.
