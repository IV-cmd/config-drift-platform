import json
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from io import BytesIO
from typing import Any

from minio import Minio
from minio.commonconfig import CopySource
from minio.error import S3Error
from sqlalchemy import select
from sqlalchemy.orm import Session
from urllib3 import PoolManager, Retry, Timeout

from app.models.facts import CollectionRun, Fact
from app.services.evidence import EvidenceUnavailable
from app.services.evidence_runs import as_utc
from app.settings import Settings

HOT = "snapshots-hot"
COLD = "snapshots-cold"


def retention_store(settings: Settings) -> Minio:
    if not (
        settings.retention_endpoint
        and settings.retention_access_key
        and settings.retention_secret_key
    ):
        raise EvidenceUnavailable("MinIO retention storage was not configured")
    return Minio(
        settings.retention_endpoint,
        access_key=settings.retention_access_key,
        secret_key=settings.retention_secret_key.get_secret_value(),
        secure=False,
        http_client=PoolManager(
            timeout=Timeout(connect=3, read=15), retries=Retry(total=1)
        ),
    )


def object_bytes(store: Minio, bucket: str, key: str) -> bytes:
    response = store.get_object(bucket, key)
    try:
        return response.read()
    finally:
        response.close()
        response.release_conn()


def _exists(store: Minio, bucket: str, key: str) -> bool:
    try:
        store.stat_object(bucket, key)
    except S3Error as error:
        if error.code == "NoSuchKey":
            return False
        raise
    return True


def _put(store: Minio, bucket: str, key: str, payload: bytes) -> None:
    store.put_object(bucket, key, BytesIO(payload), len(payload), "application/json")


def _serialize(value: Any) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def export_snapshot(session: Session, run_id: int, min_age_days: int) -> bytes:
    run = session.get(CollectionRun, run_id)
    if run is None or run.status != "ok":
        raise ValueError("Select a completed, successful fact collection run")
    finished = as_utc(run.finished_at)
    if datetime.now(UTC) - finished < timedelta(days=min_age_days):
        raise ValueError("The snapshot is younger than the retention policy")
    facts = session.scalars(
        select(Fact).where(Fact.collection_run_id == run.id).order_by(Fact.id)
    )
    return _serialize(
        {
            "collection_run_id": run.id,
            "source": run.source,
            "finished_at": finished.isoformat(),
            "schema_version": 1,
            "facts": [
                {"subject": fact.subject, "key": fact.key, "value": fact.value}
                for fact in facts
            ],
        }
    )


def stage_snapshot(store: Minio, run_id: int, payload: bytes) -> dict[str, Any]:
    for bucket in (HOT, COLD):
        if not store.bucket_exists(bucket):
            try:
                store.make_bucket(bucket)
            except S3Error as error:
                if error.code != "BucketAlreadyOwnedByYou":
                    raise

    key = f"runs/{run_id}.json"
    if _exists(store, COLD, key):
        return {"hot_key": f"{HOT}/{key}", "status": "already copied"}
    if not _exists(store, HOT, key):
        _put(store, HOT, key, payload)
    return {"hot_key": f"{HOT}/{key}", "status": "staged"}


def migrate_snapshot(store: Minio, run_id: int, payload: bytes) -> dict[str, Any]:
    key = f"runs/{run_id}.json"
    verified_key = f"verified/{run_id}.json"
    migrated_key = f"migrated/{run_id}.json"
    expected = sha256(payload).hexdigest()
    if not store.bucket_exists(HOT) or not store.bucket_exists(COLD):
        raise ValueError("Stage the snapshot export before migrating it")
    if not _exists(store, COLD, key):
        if not _exists(store, HOT, key):
            raise ValueError("Stage the snapshot export before migrating it")
        store.copy_object(COLD, key, CopySource(HOT, key))
    readback = object_bytes(store, COLD, key)
    if len(readback) != len(payload) or sha256(readback).hexdigest() != expected:
        raise ValueError("Cold object checksum did not match. Hot copy was retained")

    if _exists(store, COLD, migrated_key):
        stored: dict[str, Any] = json.loads(object_bytes(store, COLD, migrated_key))
        return stored
    receipt = {
        "collection_run_id": run_id,
        "hot_key": f"{HOT}/{key}",
        "cold_key": f"{COLD}/{key}",
        "sha256": expected,
        "bytes": len(payload),
        "verified_at": datetime.now(UTC).isoformat(),
    }
    _put(store, COLD, verified_key, _serialize(receipt))
    store.remove_object(HOT, key)
    receipt["migrated_at"] = datetime.now(UTC).isoformat()
    _put(store, COLD, migrated_key, _serialize(receipt))
    return receipt
