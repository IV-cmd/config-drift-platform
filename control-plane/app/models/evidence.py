from datetime import datetime
from typing import Literal

from pydantic import JsonValue
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.facts import Base
from app.types import RunStatus

type Category = Literal[
    "vulnerability",
    "rbac",
    "network_policy",
    "certificate",
    "retention",
    "drift",
    "remediation",
]
type Verdict = Literal["pass", "fail", "warn", "unknown"]

_json = JSON().with_variant(JSONB(), "postgresql")


class EvidenceRun(Base):
    __tablename__ = "evidence_runs"

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[RunStatus] = mapped_column(String(16))
    collector_results: Mapped[dict[str, dict[str, JsonValue]]] = mapped_column(_json)


class EvidenceItem(Base):
    __tablename__ = "evidence_items"

    id: Mapped[int] = mapped_column(primary_key=True)
    evidence_run_id: Mapped[int] = mapped_column(
        ForeignKey("evidence_runs.id"), index=True
    )
    category: Mapped[Category] = mapped_column(String(24))
    subject: Mapped[str] = mapped_column(Text)
    status: Mapped[Verdict] = mapped_column(String(16))
    detail: Mapped[dict[str, JsonValue]] = mapped_column(_json)
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
