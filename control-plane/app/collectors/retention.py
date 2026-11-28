import json
from typing import Literal

from app.services.evidence import Evidence, retention
from app.services.retention import COLD, object_bytes, retention_store
from app.settings import Settings


def audit_retention(settings: Settings) -> list[Evidence]:
    store = retention_store(settings)
    items = []
    if store.bucket_exists(COLD):
        finished = {
            item.object_name.removeprefix("migrated/")
            for item in store.list_objects(COLD, prefix="migrated/", recursive=True)
            if item.object_name is not None
        }
        verified = {
            item.object_name.removeprefix("verified/")
            for item in store.list_objects(COLD, prefix="verified/", recursive=True)
            if item.object_name is not None
        }
        for name in sorted(finished | verified):
            phase: Literal["verified", "migrated"] = (
                "migrated" if name in finished else "verified"
            )
            raw = json.loads(object_bytes(store, COLD, f"{phase}/{name}"))
            items.append(retention(raw, phase))
    return items or [
        Evidence(
            "retention",
            "snapshot-exports",
            "unknown",
            {"reason": "No migration receipts"},
        )
    ]
