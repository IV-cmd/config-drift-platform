#!/usr/bin/env bash
set -euo pipefail
umask 077
repo_root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
source "$repo_root/scripts/evidence-env.sh"
source "$repo_root/deploy/.env.evidence"

export AWS_ACCESS_KEY_ID="$RETENTION_ACCESS_KEY" AWS_SECRET_ACCESS_KEY="$RETENTION_SECRET_KEY"
export MINIO_USER="$RETENTION_ACCESS_KEY" MINIO_PASSWORD="$RETENTION_SECRET_KEY"

if [[ ${1:-} == init ]]; then
    bash "$repo_root/scripts/platform-env.sh"
    compose=(docker compose --env-file "$repo_root/deploy/.env.platform" -f "$repo_root/deploy/docker-compose.yml"
        --env-file "$repo_root/deploy/.env.evidence" -f "$repo_root/deploy/evidence.compose.yml")
    "${compose[@]}" up -d --no-deps minio
    "${compose[@]}" run --build --rm --no-deps -T control-plane python - <<'PY'
import time

from minio.commonconfig import ENABLED
from minio.error import S3Error
from minio.versioningconfig import VersioningConfig
from urllib.request import urlopen

from app.services.retention import retention_store
from app.settings import Settings

for attempt in range(30):
    try:
        with urlopen("http://minio:9000/minio/health/ready", timeout=2):
            break
    except OSError:
        if attempt == 29:
            raise
        time.sleep(1)

store = retention_store(Settings())
try:
    if not store.bucket_exists("terraform-state"):
        store.make_bucket("terraform-state")
except S3Error as error:
    if error.code != "BucketAlreadyOwnedByYou":
        raise
store.set_bucket_versioning("terraform-state", VersioningConfig(ENABLED))
PY
fi

exec terraform -chdir="$repo_root/infra/terraform" "$@"
