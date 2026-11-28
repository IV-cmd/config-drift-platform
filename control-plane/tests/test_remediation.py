from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, select
from sqlalchemy.orm import Session

from app.main import create_app
from app.models.remediation import Remediation
from app.services.collection import CollectionError, Observation, collect
from app.services.drift import StateFact
from app.services.drift_evaluation import evaluate
from app.services.remediation import (
    DEMO_KEY,
    DEMO_SUBJECT,
    FindingSelector,
    RemediationRejected,
    remediate,
)
from app.settings import Settings

desired = StateFact("ansible", DEMO_SUBJECT, DEMO_KEY, "info")
selector = FindingSelector("mismatch", *desired.identity)


def observations(value: str) -> list[Observation]:
    return [
        Observation(DEMO_SUBJECT, "os_distribution", "Debian"),
        Observation(DEMO_SUBJECT, DEMO_KEY, value),
    ]


@pytest.fixture
def engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Engine:
    url = f"sqlite:///{tmp_path / 'remediation.db'}"
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config("alembic.ini"), "head")
    return create_engine(url)


@pytest.mark.parametrize(
    ("post_value", "action_error", "outcome"),
    [
        ("info", None, "success"),
        (None, None, "partial"),
        ("debug", "Ansible timed out", "failed"),
        ("info", "Ansible timed out", "partial"),
    ],
)
def test_audit_after_fresh_verification(
    engine: Engine, post_value: str | None, action_error: str | None, outcome: str
) -> None:
    original = collect(engine, "ansible", lambda: observations("debug"))
    report = evaluate(engine, [desired])
    applied = False

    def read() -> list[Observation]:
        if not applied:
            return observations("debug")
        if post_value is None:
            raise CollectionError("Host unavailable")
        return observations(post_value)

    def enforce(value: str) -> str | None:
        nonlocal applied
        assert value == "info"
        with Session(engine) as session:
            active = session.scalars(select(Remediation)).one()
            assert active.status == "running"
            assert active.pre_state is not None
        with pytest.raises(RemediationRejected, match="already active"):
            remediate(engine, report.id, selector, [desired], read, enforce)
        applied = True
        return action_error

    result = remediate(engine, report.id, selector, [desired], read, enforce)
    with Session(engine) as session:
        stored = session.scalars(select(Remediation)).one()
        assert stored.id == result.id
        assert stored.status == outcome
        assert stored.report_id == report.id
        assert stored.finding["key"] == DEMO_KEY
        assert stored.pre_state is not None
        assert stored.pre_state["value"] == "debug"
        assert stored.pre_state["collection_run_id"] == original.id + 1
        assert stored.post_state is not None
        assert stored.post_state["collection_run_id"] == original.id + 2
        assert stored.post_state["verified"] is (post_value is not None)
        assert stored.post_state["value"] == post_value
        assert stored.finished_at is not None


def test_preflight_rejects_already_fixed_finding(engine: Engine) -> None:
    collect(engine, "ansible", lambda: observations("debug"))
    report = evaluate(engine, [desired])

    def enforce(_: str) -> None:
        pytest.fail("A stale finding reached the write path")

    with pytest.raises(RemediationRejected, match="Current state differs"):
        remediate(
            engine,
            report.id,
            selector,
            [desired],
            lambda: observations("info"),
            enforce,
        )
    with Session(engine) as session:
        stored = session.scalars(select(Remediation)).one()
        assert stored.status == "failed"
        assert stored.action_taken is None
        assert stored.post_state is None


def test_remediation_api_requires_explicit_enablement() -> None:
    with TestClient(create_app(Settings(ansible_remediation_enabled=False))) as client:
        response = client.post(
            "/api/v1/drift/reports/1/remediate",
            json={
                "kind": "mismatch",
                "source": "ansible",
                "subject": DEMO_SUBJECT,
                "key": DEMO_KEY,
            },
        )
    assert response.status_code == 503
    assert response.json() == {"detail": "Remediation is disabled"}
