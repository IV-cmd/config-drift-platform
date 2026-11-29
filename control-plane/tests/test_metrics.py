from pathlib import Path

from fastapi.testclient import TestClient
from prometheus_client.parser import text_string_to_metric_families

from app.main import create_app
from app.models.facts import Base
from app.services.collection import CollectionError, Observation, collect
from app.services.evidence import Evidence, EvidenceUnavailable
from app.services.evidence_runs import gather_evidence
from app.settings import Settings


def test_metrics_track_persisted_outcomes_and_bound_http_labels(tmp_path: Path) -> None:
    settings = Settings(database_url=f"sqlite:///{tmp_path / 'metrics.db'}")
    app = create_app(settings)

    def unavailable() -> list[Evidence]:
        raise EvidenceUnavailable("TLS collector offline")

    def failed_collection() -> list[Observation]:
        raise CollectionError("Kubernetes unavailable")

    with TestClient(app) as client:
        engine = app.state.engine
        Base.metadata.create_all(engine)
        collect(engine, "k8s", failed_collection)
        for _ in range(2):
            run = gather_evidence(
                engine,
                {
                    "vulnerability": lambda: [
                        Evidence("vulnerability", "image", "fail", {})
                    ],
                    "certificate": unavailable,
                },
            )
            assert client.get(f"/api/v1/evidence/runs/{run.id}").status_code == 200
        assert client.get("/healthz").status_code == 200
        samples = _samples(client)
        assert samples["platform_collection_runs_total", "k8s", "failed"] == 1
        assert (
            samples["platform_evidence_collector_runs_total", "vulnerability", "ok"]
            == 2
        )
        assert (
            samples["platform_evidence_collector_runs_total", "certificate", "failed"]
            == 2
        )
        http = {
            key: value
            for key, value in samples.items()
            if key[0] == "platform_http_request_duration_seconds_count" and value
        }
        assert http == {
            (
                "platform_http_request_duration_seconds_count",
                "GET",
                "/api/v1/evidence/runs/{run_id}",
                "2xx",
            ): 2
        }

    with TestClient(create_app(settings)) as client:
        samples = _samples(client)
        assert samples["platform_collection_runs_total", "k8s", "failed"] == 1
        name = "platform_http_request_duration_seconds_count"
        route = "/api/v1/evidence/runs/{run_id}"
        assert samples[name, "GET", route, "2xx"] == 0
        assert samples[name, "GET", route, "5xx"] == 0


def _samples(client: TestClient) -> dict[tuple[str, ...], float]:
    response = client.get("/metrics")
    assert response.status_code == 200
    return {
        (sample.name, *sample.labels.values()): sample.value
        for family in text_string_to_metric_families(response.text)
        for sample in family.samples
    }
