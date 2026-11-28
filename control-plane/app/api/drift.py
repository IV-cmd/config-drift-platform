from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Request, status
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.api.params import Limit, Offset
from app.models.drift import DriftEvaluation
from app.services.desired_state import ManifestError, load_desired_state
from app.services.drift import DriftReport
from app.services.drift_evaluation import evaluate
from app.settings import Settings
from app.types import RunStatus, Source

router = APIRouter(prefix="/api/v1/drift")


class SourceResult(BaseModel):
    status: RunStatus | Literal["not_collected"]
    latest_run_id: int | None
    snapshot_id: int | None
    error: str | None


class ReportSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evaluated_at: datetime
    sources: dict[Source, SourceResult]
    counts: dict[str, int]

    @field_validator("evaluated_at")
    @classmethod
    def as_utc(cls, value: datetime) -> datetime:
        # SQLite returns naive timestamps. Evaluations are always written in UTC.
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value


class ReportResponse(ReportSummary):
    report: DriftReport


@router.post(
    "/evaluate", response_model=ReportResponse, status_code=status.HTTP_201_CREATED
)
def evaluate_drift(request: Request) -> DriftEvaluation:
    engine: Engine = request.app.state.engine
    settings: Settings = request.app.state.settings
    if settings.desired_state_manifest is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Set DESIRED_STATE_MANIFEST"
        )
    try:
        desired = load_desired_state(settings.desired_state_manifest)
    except ManifestError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
    return evaluate(engine, desired)


@router.get("/reports", response_model=list[ReportSummary])
def list_reports(
    request: Request, limit: Limit = 100, offset: Offset = 0
) -> list[DriftEvaluation]:
    engine: Engine = request.app.state.engine
    query = select(DriftEvaluation).order_by(DriftEvaluation.id.desc())
    with Session(engine) as session:
        return list(session.scalars(query.limit(limit).offset(offset)))


@router.get("/reports/{report_id}", response_model=ReportResponse, name="drift_report")
def get_report(
    request: Request, report_id: Annotated[int, Path(ge=1)]
) -> DriftEvaluation:
    engine: Engine = request.app.state.engine
    with Session(engine) as session:
        report = session.get(DriftEvaluation, report_id)
    if report is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Drift report not found")
    return report
