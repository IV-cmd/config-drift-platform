import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime

from pydantic import JsonValue
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models.facts import CollectionRun, Fact
from app.types import RunStatus, Source

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Observation:
    subject: str
    key: str
    value: JsonValue


class CollectionError(Exception):
    pass


class PartialCollection(CollectionError):
    def __init__(
        self,
        message: str,
        *,
        completed_subjects: list[str],
        observations: list[Observation],
    ) -> None:
        super().__init__(message)
        self.completed_subjects = completed_subjects
        self.observations = observations


def collect(
    engine: Engine, source: Source, read: Callable[[], list[Observation]]
) -> CollectionRun:
    started_at = datetime.now(UTC)
    status: RunStatus = "ok"
    error_message = None
    completed_subjects = None
    try:
        observations = read()
    except PartialCollection as error:
        status = "partial"
        error_message = str(error)
        completed_subjects = error.completed_subjects
        observations = error.observations
    except CollectionError as error:
        return _save_run(engine, source, started_at, "failed", error=str(error))
    except Exception:
        logger.exception("Unexpected %s collector error", source)
        return _save_run(engine, source, started_at, "failed", error="Collector error")

    try:
        return _save_run(
            engine,
            source,
            started_at,
            status,
            observations=observations,
            error=error_message,
            completed_subjects=completed_subjects,
        )
    except SQLAlchemyError as error:
        logger.warning("Could not store %s facts (%s)", source, type(error).__name__)
        return _save_run(
            engine, source, started_at, "failed", error="Fact write failed"
        )


def _save_run(
    engine: Engine,
    source: Source,
    started_at: datetime,
    status: RunStatus,
    *,
    observations: Sequence[Observation] = (),
    error: str | None = None,
    completed_subjects: list[str] | None = None,
) -> CollectionRun:
    finished_at = datetime.now(UTC)
    run = CollectionRun(
        source=source,
        started_at=started_at,
        finished_at=finished_at,
        status=status,
        error=error,
        completed_subjects=completed_subjects,
    )
    with Session(engine, expire_on_commit=False) as session, session.begin():
        session.add(run)
        if observations:
            session.flush()
            session.add_all(
                Fact(
                    source=source,
                    subject=fact.subject,
                    key=fact.key,
                    value=fact.value,
                    collected_at=finished_at,
                    collection_run_id=run.id,
                )
                for fact in observations
            )
    return run
