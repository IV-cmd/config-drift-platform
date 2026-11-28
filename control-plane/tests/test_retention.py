from unittest.mock import Mock

import pytest
from minio import Minio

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
