from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.collection import CollectionError, Observation, collect
from app.settings import Settings


def test_evaluation_preserves_history_after_a_failed_collection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    database_url = f"sqlite:///{tmp_path / 'drift.db'}"
    monkeypatch.setenv("DATABASE_URL", database_url)
    command.upgrade(Config("alembic.ini"), "head")
    manifest = tmp_path / "desired.yaml"
    manifest.write_text(
        "- source: k8s\n  subject: deployment/default/web\n"
        "  key: replicas\n  value: 2\n",
        encoding="utf-8",
    )
    app = create_app(
        Settings(database_url=database_url, desired_state_manifest=manifest)
    )

    def unavailable() -> list[Observation]:
        raise CollectionError("Cluster unavailable")

    with TestClient(app) as client:
        engine = app.state.engine
        first_run = collect(
            engine,
            "k8s",
            lambda: [Observation("deployment/default/web", "replicas", 3)],
        )
        response = client.post("/api/v1/drift/evaluate")
        assert response.status_code == 201
        first = response.json()
        assert first["sources"]["k8s"]["snapshot_id"] == first_run.id
        assert first["counts"] == {
            "missing": 0,
            "mismatch": 1,
            "unexpected": 0,
            "unverified": 0,
        }

        failed_run = collect(engine, "k8s", unavailable)
        response = client.post("/api/v1/drift/evaluate")
        assert response.status_code == 201
        latest = response.json()
        assert latest["sources"]["k8s"] == {
            "status": "failed",
            "latest_run_id": failed_run.id,
            "snapshot_id": None,
            "error": "Cluster unavailable",
        }
        assert latest["report"] == {
            "missing": [],
            "mismatch": [],
            "unexpected": [],
            "unverified": [{"source": "k8s", "subject": "deployment/default/web"}],
        }
        reports = client.get("/api/v1/drift/reports")
        assert [item["id"] for item in reports.json()] == [latest["id"], first["id"]]
        assert client.get(f"/api/v1/drift/reports/{first['id']}").json() == first
