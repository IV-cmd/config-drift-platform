import os

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.models.facts import CollectionRun, Fact
from app.services.collection import Observation, collect


def test_failed_fact_write_rolls_back_run_and_facts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("Set TEST_DATABASE_URL to an isolated Postgres database")

    monkeypatch.setenv("DATABASE_URL", database_url)
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_engine(database_url)
    duplicate = Observation("deployment/default/nginx", "replicas", 1)
    try:
        with Session(engine) as session:
            before = session.scalar(select(func.max(CollectionRun.id))) or 0
            before_facts = session.scalar(select(func.count()).select_from(Fact))

        result = collect(engine, "k8s", lambda: [duplicate, duplicate])

        with Session(engine) as session:
            runs = session.scalars(
                select(CollectionRun).where(CollectionRun.id > before)
            ).all()
            assert [(run.id, run.status, run.error) for run in runs] == [
                (result.id, "failed", "Fact write failed")
            ]
            assert (
                session.scalar(select(func.count()).select_from(Fact)) == before_facts
            )
    finally:
        engine.dispose()
