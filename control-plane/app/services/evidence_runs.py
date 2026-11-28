import logging
from collections.abc import Callable, Mapping
from dataclasses import asdict
from datetime import UTC, datetime

from pydantic import JsonValue
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.models.drift import DriftEvaluation
from app.models.evidence import Category, EvidenceItem, EvidenceRun, Verdict
from app.models.facts import CollectionRun
from app.models.remediation import Remediation
from app.services.evidence import Evidence, EvidenceUnavailable
from app.types import RunStatus

logger = logging.getLogger(__name__)


def gather_evidence(
    engine: Engine,
    collectors: Mapping[Category, Callable[[], list[Evidence]]],
    *,
    started_at: datetime | None = None,
) -> EvidenceRun:
    started = started_at or datetime.now(UTC)
    results: dict[str, dict[str, JsonValue]] = {}
    observations: list[tuple[Evidence, datetime]] = []
    completed = 0
    for category, read in collectors.items():
        try:
            items = read()
        except Exception as error:
            message = (
                str(error)
                if isinstance(error, EvidenceUnavailable)
                else type(error).__name__
            )
            logger.warning("Evidence collector %s failed (%s)", category, message)
            items = [Evidence(category, category, "unknown", {"reason": message})]
            results[category] = {"status": "failed", "error": message, "items": 0}
        else:
            completed += 1
            results[category] = {"status": "ok", "error": None, "items": len(items)}
        observed = datetime.now(UTC)
        observations.extend((item, observed) for item in items)

    status: RunStatus = "failed"
    if completed:
        status = "ok" if completed == len(collectors) else "partial"
    with Session(engine, expire_on_commit=False) as session, session.begin():
        run = EvidenceRun(
            started_at=started,
            finished_at=datetime.now(UTC),
            status=status,
            collector_results=results,
        )
        session.add(run)
        session.flush()
        observations.extend((item, run.finished_at) for item in _history(session))
        session.add_all(
            EvidenceItem(evidence_run_id=run.id, collected_at=observed, **asdict(item))
            for item, observed in observations
        )
    return run


def as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _history(session: Session) -> list[Evidence]:
    attempts = list(
        session.scalars(select(Remediation).order_by(Remediation.id.desc()).limit(20))
    )
    latest = session.scalar(
        select(DriftEvaluation.id).order_by(DriftEvaluation.id.desc()).limit(1)
    )
    report_ids = {row.report_id for row in attempts}
    if latest is not None:
        report_ids.add(latest)

    reports = session.scalars(
        select(DriftEvaluation)
        .where(DriftEvaluation.id.in_(report_ids))
        .order_by(DriftEvaluation.id)
    )
    items = []
    for report in reports:
        status: Verdict = "pass"
        if any(
            report.counts.get(key, 0) for key in ("missing", "mismatch", "unexpected")
        ):
            status = "fail"
        elif report.counts.get("unverified", 0):
            status = "unknown"
        items.append(
            Evidence(
                "drift",
                f"drift-report/{report.id}",
                status,
                {
                    "report_id": report.id,
                    "evaluated_at": as_utc(report.evaluated_at).isoformat(),
                    "counts": {**report.counts},
                },
            )
        )
    for row in attempts:
        post_run_id = (row.post_state or {}).get("collection_run_id")
        collection = (
            session.get(CollectionRun, post_run_id)
            if type(post_run_id) is int
            else None
        )
        status = (
            "pass"
            if row.status == "success"
            else "fail"
            if row.status == "failed"
            else "warn"
        )
        items.append(
            Evidence(
                "remediation",
                f"remediation/{row.id}",
                status,
                {
                    "report_id": row.report_id,
                    "remediation_id": row.id,
                    "subject": row.subject,
                    "status": row.status,
                    "action_taken": row.action_taken,
                    "finished_at": as_utc(row.finished_at).isoformat()
                    if row.finished_at
                    else None,
                    "post_collection_run_id": post_run_id,
                    "verified_at": (
                        as_utc(collection.finished_at).isoformat()
                        if collection
                        and row.post_state
                        and row.post_state.get("verified")
                        else None
                    ),
                },
            )
        )
    return items
