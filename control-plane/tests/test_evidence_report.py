from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.main import create_app
from app.models.remediation import Remediation
from app.services.collection import Observation, collect
from app.services.drift import StateFact
from app.services.drift_evaluation import evaluate
from app.services.evidence import Evidence, EvidenceUnavailable
from app.services.evidence_runs import gather_evidence
from app.settings import Settings


def test_partial_report_keeps_findings_and_remediation_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    url = f"sqlite:///{tmp_path / 'evidence.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(url)
    subject = "host/vm-a"
    collect(
        engine, "ansible", lambda: [Observation(subject, "config.log_level", "debug")]
    )
    report = evaluate(
        engine, [StateFact("ansible", subject, "config.log_level", "info")]
    )
    fresh = collect(
        engine, "ansible", lambda: [Observation(subject, "config.log_level", "info")]
    )
    with Session(engine, expire_on_commit=False) as session, session.begin():
        attempt = Remediation(
            report_id=report.id,
            subject=subject,
            finding={"key": "config.log_level"},
            action_taken="Set log level",
            status="success",
            created_at=datetime.now(UTC),
            finished_at=datetime.now(UTC),
            post_state={"verified": True, "collection_run_id": fresh.id},
        )
        session.add(attempt)

    def unavailable() -> list[Evidence]:
        raise EvidenceUnavailable("Trivy image scan did not complete")

    rbac = Evidence("rbac", "example-binding", "fail", {"reason": "Wildcard resource"})
    partial = gather_evidence(
        engine, {"vulnerability": unavailable, "rbac": lambda: [rbac]}
    )
    assert partial.status == "partial"

    with TestClient(create_app(Settings(database_url=url))) as client:
        view = client.get("/api/v1/evidence/report").json()
        assert view["run"]["id"] == partial.id
        assert view["summary"]["rbac"]["fail"] == 1
        assert view["summary"]["vulnerability"]["unknown"] == 1
        remediation = next(
            item for item in view["items"] if item["category"] == "remediation"
        )
        assert remediation["detail"]["report_id"] == report.id
        assert remediation["detail"]["remediation_id"] == attempt.id
        assert remediation["detail"]["post_collection_run_id"] == fresh.id
        assert remediation["detail"]["verified_at"]

        full = gather_evidence(engine, {"rbac": lambda: [rbac]})
        assert full.status == "ok"
        assert [row["id"] for row in client.get("/api/v1/evidence/runs").json()] == [
            full.id,
            partial.id,
        ]
        assert client.get(f"/api/v1/evidence/runs/{partial.id}").json() == view
        download = client.get(
            f"/api/v1/evidence/report?format=markdown&run_id={partial.id}"
        )
        assert (
            download.headers["Content-Disposition"]
            == f'attachment; filename="evidence-{partial.id}.md"'
        )
        report_url = f"http://testserver/api/v1/drift/reports/{report.id}"
        assert f"[Drift report {report.id}]({report_url})" in download.text
        assert f"[Remediation history]({report_url}/remediations)" in download.text
        assert "example-binding" in download.text
    engine.dispose()
