#!/usr/bin/env bash
# Sourced by evidence-dev and Terraform. repo_root is set by the caller.
(
    file="$repo_root/deploy/.env.evidence"
    if [[ ! -e "$file" ]]; then
        umask 077
        tmp=$(mktemp "$file.XXXXXX")
        trap 'rm -f -- "$tmp"' EXIT
        {
            printf 'RETENTION_ACCESS_KEY=%s\n' "$(openssl rand -hex 12)"
            printf 'RETENTION_SECRET_KEY=%s\n' "$(openssl rand -hex 24)"
        } > "$tmp"
        ln "$tmp" "$file" || test -s "$file"
    fi
)
