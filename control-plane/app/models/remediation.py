from datetime import datetime
from typing import Literal

from pydantic import JsonValue
from sqlalchemy import JSON, CheckConstraint, DateTime, ForeignKey, Index, String, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.models.facts import Base

type RemediationStatus = Literal["running", "success", "failed", "partial"]

_running = text("status = 'running'")
_json = JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")


class Remediation(Base):
    __tablename__ = "remediations"
    __table_args__ = (
        CheckConstraint(
            "status IN ('running', 'success', 'failed', 'partial')",
            name="ck_remediation_status",
        ),
        Index(
            "uq_running_remediation_subject",
            "subject",
            unique=True,
            postgresql_where=_running,
            sqlite_where=_running,
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    report_id: Mapped[int] = mapped_column(ForeignKey("drift_reports.id"), index=True)
    subject: Mapped[str] = mapped_column(String(128))
    finding: Mapped[dict[str, JsonValue]] = mapped_column(_json)
    action_taken: Mapped[str | None]
    status: Mapped[RemediationStatus] = mapped_column(String(16))
    pre_state: Mapped[dict[str, JsonValue] | None] = mapped_column(_json)
    post_state: Mapped[dict[str, JsonValue] | None] = mapped_column(_json)
    error: Mapped[str | None]
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
