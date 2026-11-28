from datetime import datetime
from functools import partial
from typing import Annotated

from fastapi import APIRouter, Query, Request, status
from pydantic import BaseModel, ConfigDict, JsonValue
from sqlalchemy import Engine, select
from sqlalchemy.orm import Session

from app.collectors.ansible import collect_ansible
from app.collectors.k8s import collect_kubernetes
from app.models.facts import CollectionRun, Fact
from app.services.collection import collect
from app.settings import Settings
from app.types import RunStatus, Source

router = APIRouter(prefix="/api/v1")
type Limit = Annotated[int, Query(ge=1, le=500)]
type Offset = Annotated[int, Query(ge=0)]


class RunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: Source
    started_at: datetime
    finished_at: datetime
    status: RunStatus
    error: str | None


class FactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source: Source
    subject: str
    key: str
    value: JsonValue
    collected_at: datetime
    collection_run_id: int


@router.post(
    "/collect/{source}", response_model=RunResponse, status_code=status.HTTP_201_CREATED
)
def trigger(source: Source, request: Request) -> CollectionRun:
    engine: Engine = request.app.state.engine
    settings: Settings = request.app.state.settings
    read = (
        partial(collect_kubernetes, settings.kubeconfig)
        if source == "k8s"
        else partial(
            collect_ansible, settings.ansible_playbook, settings.ansible_inventory
        )
    )
    return collect(engine, source, read)


@router.get("/facts", response_model=list[FactResponse])
def list_facts(
    request: Request,
    source: Source | None = None,
    subject: str | None = None,
    collection_run_id: Annotated[int | None, Query(ge=1)] = None,
    limit: Limit = 100,
    offset: Offset = 0,
) -> list[Fact]:
    engine: Engine = request.app.state.engine
    query = (
        select(Fact)
        .join(CollectionRun)
        .where(CollectionRun.status == "ok")
        .order_by(Fact.id.desc())
        .limit(limit)
        .offset(offset)
    )
    if source is not None:
        query = query.where(Fact.source == source)
    if subject is not None:
        query = query.where(Fact.subject == subject)
    if collection_run_id is not None:
        query = query.where(Fact.collection_run_id == collection_run_id)
    with Session(engine) as session:
        return list(session.scalars(query))


@router.get("/runs", response_model=list[RunResponse])
def list_runs(
    request: Request, limit: Limit = 100, offset: Offset = 0
) -> list[CollectionRun]:
    engine: Engine = request.app.state.engine
    query = (
        select(CollectionRun)
        .order_by(CollectionRun.id.desc())
        .limit(limit)
        .offset(offset)
    )
    with Session(engine) as session:
        return list(session.scalars(query))
