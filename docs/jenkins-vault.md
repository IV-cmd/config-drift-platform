# Jenkins with Vault

This lab uses Docker Compose on a Linux host with a local Docker socket, kind,
kubectl, Make and Python 3. Run `make ci-dev`. If Terraform already manages
evidence RBAC, run `make ci-dev EVIDENCE_MANAGED_RBAC=1`. This starts the
evidence lab, Vault and a single Jenkins LTS controller. Jenkins listens at
[localhost:8080](http://127.0.0.1:8080). Vault is reachable on the Compose CI
network.

## Set up the pipeline

1. Unlock Jenkins with the controller's one-time setup credential from
   `/var/jenkins_home/secrets/initialAdminPassword` inside the Jenkins container.
2. Choose **Select plugins to install**, deselect the suggestions and continue.
   The image already installs Pipeline and Git. Create your local admin account.
3. Create a **Pipeline** job. In **Pipeline script from SCM**, choose **Git**,
   enter `https://github.com/IV-cmd/config-drift-platform.git`, set the branch to
   `*/main` and leave the script path as `Jenkinsfile`.
4. Run the job once to register its parameters. Run **Build with Parameters**
   with `LIVE_SMOKE` enabled to check the connected lab.

The pipeline runs Ruff, strict mypy, pytest with a disposable PostgreSQL
container, and a Docker build. The smoke stage authenticates to MinIO and both
SSH targets with the fetched credentials, then triggers real Kubernetes and
Ansible fact collection through FastAPI. The Jenkins controller uses the
existing lab network and lets the API handle kind connectivity. The GitHub
Actions drift smoke independently checks a live replica mismatch and restoration.

## Follow the credentials

The seed script puts the generated platform PostgreSQL password, MinIO keys and
Ansible key in Vault KV at `secret/platform`. It issues a read-only, 24-hour
token and mounts that token into Jenkins as a read-only file. The Vault root
token stays out of Jenkins. At runtime the test and smoke stages read the KV
path over the Vault HTTP API. Test PostgreSQL uses the fetched password. The
smoke stage writes the fetched SSH key in a private temporary directory,
checks the targets with pinned host keys, and removes the directory on exit.
Pipeline logs record outcomes and run IDs.

Vault dev mode starts unsealed, uses memory and serves HTTP on the lab network.
A Vault restart loses its data and invalidates the Jenkins token. Rerun
`make ci-dev` to reseed after a restart, on token expiry or after recreating
the control plane and its SSH key. A denied or unavailable Vault read fails
the corresponding pipeline stage.

The single controller runs the jobs itself. Its Docker socket gives jobs
control of the local Docker daemon, so this setup is for trusted local builds.
The bootstrap scripts retain generated local configuration in ignored files
so the lab can start independently. These are static development credentials.
