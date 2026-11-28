# Fact contract

A fact belongs to one collection run. Its identity within a run is `(subject, key)`.
Use `source`, `subject`, and `key` to identify the same observation across runs.
`value` is JSONB in Postgres. Every fact in a run shares the run's UTC finish time
as `collected_at`. Source reads can happen at different times during the run.

## Kubernetes

| Subject | Key | Value |
| --- | --- | --- |
| `deployment/<namespace>/<name>` | `container.<name>.image` | Image string for each regular container in the deployment pod template. |
| `deployment/<namespace>/<name>` | `replicas` | Configured replica count from `spec.replicas`. |
| `deployment/<namespace>/<name>` | `labels` | Deployment metadata labels as an object. |
| `service/<namespace>/<name>` | `type` | Service type, such as `ClusterIP`. |
| `service/<namespace>/<name>` | `ports` | The API's service port objects, sorted by port, protocol, and name. |
| `namespace/<name>` | `phase` | Namespace phase from API status. |
| `cluster` | `node_count` | Number of nodes returned by the API. |
| `node/<name>` | `kubelet_version` | Reported kubelet version, when available. |
| `node/<name>` | `ready` | Kubernetes Ready condition status as `"True"`, `"False"`, or `"Unknown"`, when reported. |

The collector lists all namespaces in the configured cluster. M1 uses one cluster
per control plane.

## Ansible

All subjects use `host/<inventory_hostname>`. The same inventory name should
refer to the same target across runs.

| Key | Value |
| --- | --- |
| `os_distribution` | Distribution name from Ansible `setup`. |
| `os_version` | Distribution version string from `setup`. |
| `kernel` | Running kernel release from `setup`. |
| `users` | Sorted account names returned by the host's `getent passwd`. |
| `package.openssh-server.version` | Sorted unique installed versions from `package_facts`, when installed. |
| `package.python3.version` | Sorted unique installed versions from `package_facts`, when installed. |
| `config.log_level` | Contents of the demo file `/home/collector/demo-log-level.conf`, with one trailing newline removed. An absent file produces no fact. |

The Compose SSH targets are containers. Their kernel fact reflects the Docker
host kernel as seen from inside each container.

## Run outcomes

- `ok` means source collection completed and the run plus its facts committed together.
- `partial` means at least one Ansible target completed and at least one failed.
  The run retains the error, the completed subjects, and their observations.
  The facts API serves complete snapshots. Drift evaluation can read partial
  observations for the recorded subjects. Older partial runs have no subject
  coverage and leave every managed subject unverified.
- `failed` means collection or persistence failed. The run retains the error and
  publishes zero facts when Postgres is available to record it.

Another collection creates a new run and new facts. Old snapshots stay queryable.
