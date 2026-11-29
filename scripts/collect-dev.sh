#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
cluster=${KIND_CLUSTER_NAME:-config-drift}
bash "$repo_root/scripts/platform-env.sh"
files=(--env-file "$repo_root/deploy/.env.platform" -f "$repo_root/deploy/docker-compose.yml"
    -f "$repo_root/deploy/collect.compose.yml")
if [[ ${EVIDENCE_DEV:-0} == 1 ]]; then
    files+=(--env-file "$repo_root/deploy/.env.evidence" -f "$repo_root/deploy/evidence.compose.yml")
fi
compose() {
    docker compose "${files[@]}" "$@"
}

if ! kind get clusters | grep -Fxq -- "$cluster"; then
    "$repo_root/scripts/bootstrap-kind.sh"
fi
kubectl --context "kind-$cluster" apply -f "$repo_root/deploy/kind/drift-demo.yml"
compose up --build --detach --wait

kind get kubeconfig --internal --name "$cluster" | compose exec -T control-plane sh -ec '
    umask 077
    mkdir -p ~/.kube ~/.ssh
    cat > ~/.kube/config
    test -s ~/.ssh/id_ed25519 || ssh-keygen -q -t ed25519 -N "" -f ~/.ssh/id_ed25519
'
for target in vm-a vm-b; do
    compose exec -T control-plane cat /home/control-plane/.ssh/id_ed25519.pub \
        | compose exec -T --user collector "$target" sh -ec '
            umask 077
            mkdir -p /home/collector/.ssh
            cat > /home/collector/.ssh/authorized_keys
        '
done
{
    for target in vm-a vm-b; do
        public_key=$(compose exec -T "$target" cat /etc/ssh/ssh_host_ed25519_key.pub)
        printf '%s %s\n' "$target" "$public_key"
    done
} | compose exec -T control-plane sh -ec 'umask 077; cat > ~/.ssh/known_hosts'
