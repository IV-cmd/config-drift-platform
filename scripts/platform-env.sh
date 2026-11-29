#!/usr/bin/env bash
set -euo pipefail
umask 077
repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
file="$repo_root/deploy/.env.platform"
if [[ ! -e "$file" ]]; then
    tmp=$(mktemp "$file.XXXXXX")
    trap 'rm -f -- "$tmp"' EXIT
    printf 'POSTGRES_PASSWORD=%s\n' "$(openssl rand -hex 24)" > "$tmp"
    ln "$tmp" "$file" || test -s "$file"
fi
