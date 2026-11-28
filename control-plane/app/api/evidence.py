import json
from datetime import datetime
from html import escape
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, JsonValue, field_validator
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.api.params import Limit, Offset
from app.models.evidence import Category, EvidenceItem, EvidenceRun, Verdict
from app.services.evidence_runs import as_utc
from app.types import RunStatus

router = APIRouter(prefix="/api/v1/evidence")


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    started_at: datetime
    finished_at: datetime
    status: RunStatus
    collector_results: dict[str, dict[str, JsonValue]]

    @field_validator("started_at", "finished_at")
    @classmethod
    def utc_timestamps(cls, value: datetime) -> datetime:
        return as_utc(value)


class ItemResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: Category
    subject: str
    status: Verdict
    detail: dict[str, JsonValue]
    collected_at: datetime

    @field_validator("collected_at")
    @classmethod
    def utc_timestamp(cls, value: datetime) -> datetime:
        return as_utc(value)


class EvidenceReport(BaseModel):
    run: RunResponse
    summary: dict[Category, dict[Verdict, int]]
    items: list[ItemResponse]


def _read_report(engine: Engine, run_id: int | None) -> EvidenceReport:
    with Session(engine) as session:
        run = (
            session.get(EvidenceRun, run_id)
            if run_id is not None
            else session.scalar(
                select(EvidenceRun).order_by(EvidenceRun.id.desc()).limit(1)
            )
        )
        if run is None:
            raise HTTPException(404, "Evidence run not found")
        query = (
            select(EvidenceItem)
            .where(EvidenceItem.evidence_run_id == run.id)
            .order_by(EvidenceItem.category, EvidenceItem.id)
        )
        items = [ItemResponse.model_validate(item) for item in session.scalars(query)]
    summary: dict[Category, dict[Verdict, int]] = {}
    for item in items:
        totals = summary.setdefault(
            item.category, {"pass": 0, "fail": 0, "warn": 0, "unknown": 0}
        )
        totals[item.status] += 1
    return EvidenceReport(
        run=RunResponse.model_validate(run), summary=summary, items=items
    )


@router.get("/runs", response_model=list[RunResponse])
def list_runs(
    request: Request, limit: Limit = 100, offset: Offset = 0
) -> list[EvidenceRun]:
    engine: Engine = request.app.state.engine
    query = (
        select(EvidenceRun).order_by(EvidenceRun.id.desc()).limit(limit).offset(offset)
    )
    with Session(engine) as session:
        return list(session.scalars(query))


@router.get("/runs/{run_id}")
def get_run(request: Request, run_id: Annotated[int, Path(ge=1)]) -> EvidenceReport:
    return _read_report(request.app.state.engine, run_id)


@router.get("/report", response_model=EvidenceReport)
def get_report(
    request: Request,
    format: Literal["json", "markdown"] = "json",
    run_id: Annotated[int | None, Query(ge=1)] = None,
) -> EvidenceReport | Response:
    report = _read_report(request.app.state.engine, run_id)
    if format == "json":
        return report
    return Response(
        _markdown(request, report),
        media_type="text/markdown",
        headers={
            "Content-Disposition": f'attachment; filename="evidence-{report.run.id}.md"'
        },
    )


def _markdown(request: Request, report: EvidenceReport) -> str:
    run = report.run
    lines = [
        f"# Compliance evidence run {run.id}",
        "",
        f"Collected from {run.started_at.isoformat()} "
        f"to {run.finished_at.isoformat()}.",
        f"Collection status **{run.status}**.",
        "NetworkPolicy entries record configuration coverage by traffic direction.",
        "Traffic tests are needed to establish whether traffic is actually blocked.",
        "",
        "## Collector results",
        "",
    ]
    for category, result in run.collector_results.items():
        error = result.get("error")
        note = f" ({escape(str(error))})" if error else ""
        lines.append(f"- **{category}** · {result['status']}{note}")
    lines.extend(["", "## Findings by category", ""])
    for category, totals in report.summary.items():
        counts = ", ".join(f"{count} {status}" for status, count in totals.items())
        lines.append(f"- **{category}** · {counts}")
    lines.extend(["", "## Evidence items", ""])
    for item in report.items:
        lines.extend(
            [
                f"### {item.category} · {item.status}",
                "",
                f"{escape(item.subject)} · {item.collected_at.isoformat()}",
                "",
            ]
        )
        report_id = item.detail.get("report_id")
        if type(report_id) is int:
            drift_url = request.url_for("drift_report", report_id=report_id)
            lines.append(f"[Drift report {report_id}]({drift_url})")
            if item.category == "remediation":
                history_url = request.url_for(
                    "remediation_history", report_id=report_id
                )
                lines.append(f"[Remediation history]({history_url})")
            lines.append("")
        lines.extend(
            f"    {line}" for line in json.dumps(item.detail, indent=2).splitlines()
        )
        lines.append("")
    return "\n".join(lines)
