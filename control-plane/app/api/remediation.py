from datetime import UTC, datetime
from functools import partial
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Request, status
from pydantic import BaseModel, ConfigDict, JsonValue, field_validator
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.api.params import Limit, Offset
from app.collectors.ansible import collect_ansible
from app.collectors.ansible_remediation import enforce_log_level
from app.models.drift import DriftEvaluation
from app.models.remediation import Remediation, RemediationStatus
from app.services.desired_state import ManifestError, load_desired_state
from app.services.remediation import (
    FindingSelector,
    RemediationRejected,
    ReportNotFound,
    remediate,
)
from app.settings import Settings

router = APIRouter(prefix="/api/v1/drift/reports")


class RemediationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    subject: str
    finding: dict[str, JsonValue]
    action_taken: str | None
    status: RemediationStatus
    pre_state: dict[str, JsonValue] | None
    post_state: dict[str, JsonValue] | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None

    @field_validator("created_at", "finished_at")
    @classmethod
    def as_utc(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


@router.post(
    "/{report_id}/remediate",
    response_model=RemediationResponse,
    status_code=status.HTTP_201_CREATED,
)
def trigger(
    request: Request, report_id: Annotated[int, Path(ge=1)], finding: FindingSelector
) -> Remediation:
    engine: Engine = request.app.state.engine
    settings: Settings = request.app.state.settings
    if not settings.ansible_remediation_enabled:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE, "Remediation is disabled"
        )
    if (
        settings.desired_state_manifest is None
        or settings.ansible_playbook is None
        or settings.ansible_inventory is None
    ):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Remediation requires desired state and Ansible collection settings",
        )
    try:
        desired = load_desired_state(settings.desired_state_manifest)
        return remediate(
            engine,
            report_id,
            finding,
            desired,
            partial(
                collect_ansible, settings.ansible_playbook, settings.ansible_inventory
            ),
            partial(
                enforce_log_level,
                settings.ansible_playbook.with_name("remediate.yml"),
                settings.ansible_inventory,
            ),
        )
    except ManifestError as error:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(error)) from error
    except ReportNotFound as error:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(error)) from error
    except RemediationRejected as error:
        raise HTTPException(status.HTTP_409_CONFLICT, str(error)) from error


@router.get(
    "/{report_id}/remediations",
    response_model=list[RemediationResponse],
    name="remediation_history",
)
def list_remediations(
    request: Request,
    report_id: Annotated[int, Path(ge=1)],
    limit: Limit = 100,
    offset: Offset = 0,
) -> list[Remediation]:
    engine: Engine = request.app.state.engine
    with Session(engine) as session:
        if session.get(DriftEvaluation, report_id) is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Drift report not found")
        query = (
            select(Remediation)
            .where(Remediation.report_id == report_id)
            .order_by(Remediation.id.desc())
            .limit(limit)
            .offset(offset)
        )
        return list(session.scalars(query))
