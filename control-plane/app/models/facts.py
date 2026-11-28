from datetime import datetime
from typing import Literal

from pydantic import JsonValue
from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

type Source = Literal["k8s", "ansible"]
type RunStatus = Literal["ok", "partial", "failed"]


class Base(DeclarativeBase):
    pass


class CollectionRun(Base):
    __tablename__ = "collection_run"
    __table_args__ = (
        CheckConstraint("source IN ('k8s', 'ansible')", name="ck_run_source"),
        CheckConstraint("status IN ('ok', 'partial', 'failed')", name="ck_run_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[Source] = mapped_column(String(16))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[RunStatus] = mapped_column(String(16))
    error: Mapped[str | None] = mapped_column(Text)
    completed_subjects: Mapped[list[str] | None] = mapped_column(
        JSON(none_as_null=True).with_variant(JSONB(none_as_null=True), "postgresql")
    )


class Fact(Base):
    __tablename__ = "fact"
    __table_args__ = (
        UniqueConstraint("collection_run_id", "subject", "key", name="uq_fact_in_run"),
        Index("ix_fact_source_subject", "source", "subject"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[Source] = mapped_column(String(16))
    subject: Mapped[str] = mapped_column(Text)
    key: Mapped[str] = mapped_column(Text)
    value: Mapped[JsonValue] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), nullable=False
    )
    collected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    collection_run_id: Mapped[int] = mapped_column(ForeignKey("collection_run.id"))
