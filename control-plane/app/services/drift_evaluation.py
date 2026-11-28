from collections.abc import Sequence
from dataclasses import asdict
from datetime import UTC, datetime

from pydantic import JsonValue
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from app.models.drift import DriftEvaluation
from app.models.facts import CollectionRun, Fact
from app.services.drift import Snapshot, StateFact, compare_snapshots
from app.types import Source

_sources: tuple[Source, ...] = ("k8s", "ansible")


def evaluate(engine: Engine, desired: Sequence[StateFact]) -> DriftEvaluation:
    with Session(engine, expire_on_commit=False) as session, session.begin():
        snapshots, sources = _current_snapshots(session, desired)
        findings = asdict(compare_snapshots(desired, snapshots))
        evaluation = DriftEvaluation(
            evaluated_at=datetime.now(UTC),
            sources=sources,
            counts={name: len(items) for name, items in findings.items()},
            report=findings,
        )
        session.add(evaluation)
    return evaluation


def _current_snapshots(
    session: Session, desired: Sequence[StateFact]
) -> tuple[dict[Source, Snapshot], dict[str, JsonValue]]:
    latest_ids = select(func.max(CollectionRun.id)).group_by(CollectionRun.source)
    latest_runs = session.scalars(
        select(CollectionRun).where(CollectionRun.id.in_(latest_ids))
    )
    runs = {run.source: run for run in latest_runs}
    snapshots: dict[Source, Snapshot] = {}
    sources: dict[str, JsonValue] = {}

    for source in _sources:
        run = runs.get(source)
        if run is None:
            sources[source] = {
                "status": "not_collected",
                "latest_run_id": None,
                "snapshot_id": None,
                "error": None,
            }
            continue

        managed = {fact.subject for fact in desired if fact.source == source}
        completed = frozenset(run.completed_subjects or ())
        use_snapshot = bool(managed) and (
            run.status == "ok"
            or (run.status == "partial" and bool(managed & completed))
        )
        sources[source] = {
            "status": run.status,
            "latest_run_id": run.id,
            "snapshot_id": run.id if use_snapshot else None,
            "error": run.error,
        }
        if use_snapshot:
            rows = session.scalars(select(Fact).where(Fact.collection_run_id == run.id))
            facts = [
                StateFact(row.source, row.subject, row.key, row.value) for row in rows
            ]
            snapshots[source] = Snapshot(run.status, facts, completed)

    return snapshots, sources
