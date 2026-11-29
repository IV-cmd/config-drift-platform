#!/usr/bin/env bash
set -euo pipefail

repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
kind create cluster --name "${KIND_CLUSTER_NAME:-config-drift}" \
    --config "$repo_root/deploy/kind/cluster.yml" --wait 120s
