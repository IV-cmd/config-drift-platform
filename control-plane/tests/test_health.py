from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.settings import Settings


def test_health_and_readiness_with_database(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'control-plane.db'}")
    with TestClient(create_app(settings)) as client:
        for path in ("/healthz", "/readyz"):
            response = client.get(path)
            assert response.status_code == 200
            assert response.json() == {"status": "ok"}


def test_database_failure_keeps_process_healthy(tmp_path: Path) -> None:
    database = tmp_path / "missing" / "control-plane.db"
    settings = Settings(database_url=f"sqlite:///{database}")
    with TestClient(create_app(settings)) as client:
        response = client.get("/readyz")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}
        assert client.get("/healthz").status_code == 200
