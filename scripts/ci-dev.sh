#!/usr/bin/env bash
set -euo pipefail
umask 077
repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cd "$repo_root"
bash scripts/evidence-dev.sh
source deploy/.env.platform
source deploy/.env.evidence
export POSTGRES_PASSWORD RETENTION_ACCESS_KEY RETENTION_SECRET_KEY
export DOCKER_GID
DOCKER_GID=$(stat -c %g /var/run/docker.sock)
if [[ ! -s deploy/.env.vault ]]; then
    printf 'VAULT_DEV_ROOT_TOKEN_ID=%s\n' "$(openssl rand -hex 32)" > deploy/.env.vault
fi
compose=(docker compose --env-file deploy/.env.platform --env-file deploy/.env.evidence
    --env-file deploy/.env.vault -f deploy/docker-compose.yml -f deploy/collect.compose.yml
    -f deploy/evidence.compose.yml -f deploy/ci.compose.yml)
"${compose[@]}" up -d vault
vault() {
    "${compose[@]}" exec -T vault sh -ec 'export VAULT_TOKEN="$VAULT_DEV_ROOT_TOKEN_ID"; exec vault "$@"' vault "$@"
}

for ((attempt = 1; attempt <= 30; attempt++)); do
    if vault status >/dev/null 2>&1; then
        break
    fi
    if ((attempt == 30)); then
        printf '%s\n' 'Vault did not become ready.' >&2
        exit 1
    fi
    sleep 1
done

"${compose[@]}" exec -T control-plane cat /home/control-plane/.ssh/id_ed25519 \
    | python3 -c '
import json, os, sys
json.dump({
    "postgres_password": os.environ["POSTGRES_PASSWORD"],
    "minio_access_key": os.environ["RETENTION_ACCESS_KEY"],
    "minio_secret_key": os.environ["RETENTION_SECRET_KEY"],
    "ansible_private_key": sys.stdin.read(),
}, sys.stdout)
' | vault kv put -mount=secret platform - >/dev/null

vault policy write jenkins - < deploy/jenkins/ci-policy.hcl >/dev/null
token=$(vault token create -policy=jenkins -orphan -ttl=24h -field=token)
printf '%s\n' "$token" > deploy/.env.jenkins-token
"${compose[@]}" up -d --build jenkins
