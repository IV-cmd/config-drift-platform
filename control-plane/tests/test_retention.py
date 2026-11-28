from unittest.mock import Mock

import pytest
from minio import Minio
from minio.error import S3Error

from app.services.retention import migrate_snapshot


def test_checksum_mismatch_never_deletes_the_hot_object() -> None:
    store = Mock(spec=Minio)
    store.bucket_exists.return_value = True
    store.get_object.return_value.read.return_value = b"wrong"
    with pytest.raises(ValueError, match="checksum did not match"):
        migrate_snapshot(store, 1, b"right")
    store.get_object.assert_called_once_with("snapshots-cold", "runs/1.json")
    store.remove_object.assert_not_called()
    store.put_object.assert_not_called()


def test_retry_completes_missing_receipt_after_hot_object_removal() -> None:
    store = Mock(spec=Minio)
    store.bucket_exists.return_value = True
    store.get_object.return_value.read.return_value = b"snapshot"
    missing = S3Error(Mock(), "NoSuchKey", None, None, None, None)
    store.stat_object.side_effect = [None, missing, None, missing]
    store.put_object.side_effect = [None, OSError("receipt unavailable"), None, None]

    with pytest.raises(OSError, match="receipt unavailable"):
        migrate_snapshot(store, 1, b"snapshot")
    store.remove_object.assert_called_once_with("snapshots-hot", "runs/1.json")

    receipt = migrate_snapshot(store, 1, b"snapshot")

    assert receipt["collection_run_id"] == 1
    assert "migrated_at" in receipt
    store.copy_object.assert_not_called()
    assert store.put_object.call_args.args[:2] == ("snapshots-cold", "migrated/1.json")
