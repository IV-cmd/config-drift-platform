#!/usr/bin/env bash
set -euo pipefail
umask 077

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf -- "$tmp"' EXIT
kubectl_demo() {
    kubectl --context kind-config-drift "$@"
}

if [[ ! -e "$repo_root/deploy/.env.evidence" ]]; then
    access_key=$(openssl rand -hex 12)
    secret_key=$(openssl rand -hex 24)
    {
        printf 'RETENTION_ACCESS_KEY=%s\n' "$access_key"
        printf 'RETENTION_SECRET_KEY=%s\n' "$secret_key"
    } > "$tmp/evidence-env"
    install -m 600 "$tmp/evidence-env" "$repo_root/deploy/.env.evidence"
fi

EVIDENCE_DEV=1 "$repo_root/scripts/collect-dev.sh"
kubectl_demo apply -f "$repo_root/deploy/kind/evidence-demo.yml"
if [[ -z $(kubectl_demo -n evidence-demo get secret demo-tls -o name --ignore-not-found) ]]; then
    openssl req -x509 -newkey ed25519 -noenc -days 20 -subj /CN=evidence-demo \
        -keyout "$tmp/demo.key" -out "$tmp/demo.crt"
    kubectl_demo -n evidence-demo create secret tls demo-tls \
        --cert="$tmp/demo.crt" --key="$tmp/demo.key"
fi

kind get kubeconfig --internal --name config-drift > "$tmp/internal"
{
    kubectl --kubeconfig "$tmp/internal" config view --raw -o 'jsonpath={.clusters[0].cluster.server}{"\n"}'
    kubectl --kubeconfig "$tmp/internal" config view --raw -o 'jsonpath={.clusters[0].cluster.certificate-authority-data}{"\n"}'
    kubectl_demo -n evidence-demo create token evidence-reader
} | docker compose -f "$repo_root/deploy/docker-compose.yml" \
    -f "$repo_root/deploy/collect.compose.yml" --env-file "$repo_root/deploy/.env.evidence" \
    -f "$repo_root/deploy/evidence.compose.yml" \
    exec -T control-plane sh -ec 'umask 077; python -c "
import json
from pathlib import Path

server, ca, token = [input() for _ in range(3)]
Path.home().joinpath(\".kube/evidence\").write_text(json.dumps({
    \"apiVersion\": \"v1\", \"kind\": \"Config\", \"current-context\": \"evidence\",
    \"clusters\": [{\"name\": \"kind\", \"cluster\": {
        \"server\": server, \"certificate-authority-data\": ca
    }}],
    \"users\": [{\"name\": \"evidence-reader\", \"user\": {\"token\": token}}],
    \"contexts\": [{\"name\": \"evidence\", \"context\": {
        \"cluster\": \"kind\", \"user\": \"evidence-reader\"
    }}],
}))
"'
