"""Create collection runs and immutable fact snapshots."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "collection_run",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("error", sa.Text()),
        sa.CheckConstraint("source IN ('k8s', 'ansible')", name="ck_run_source"),
        sa.CheckConstraint(
            "status IN ('ok', 'partial', 'failed')", name="ck_run_status"
        ),
    )
    op.create_table(
        "fact",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("subject", sa.Text(), nullable=False),
        sa.Column("key", sa.Text(), nullable=False),
        sa.Column(
            "value", sa.JSON().with_variant(JSONB(), "postgresql"), nullable=False
        ),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("collection_run_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["collection_run_id"], ["collection_run.id"]),
        sa.UniqueConstraint(
            "collection_run_id", "subject", "key", name="uq_fact_in_run"
        ),
    )
    op.create_index("ix_fact_source_subject", "fact", ["source", "subject"])


def downgrade() -> None:
    op.drop_table("fact")
    op.drop_table("collection_run")
