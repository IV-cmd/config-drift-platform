"""Record remediation attempts and reserve one active write per subject."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON(none_as_null=True).with_variant(
        JSONB(none_as_null=True), "postgresql"
    )
    op.create_table(
        "remediations",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "report_id", sa.Integer(), sa.ForeignKey("drift_reports.id"), nullable=False
        ),
        sa.Column("subject", sa.String(128), nullable=False),
        sa.Column("finding", json_type, nullable=False),
        sa.Column("action_taken", sa.String()),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("pre_state", json_type),
        sa.Column("post_state", json_type),
        sa.Column("error", sa.String()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.CheckConstraint(
            "status IN ('running', 'success', 'failed', 'partial')",
            name="ck_remediation_status",
        ),
    )
    op.create_index("ix_remediations_report_id", "remediations", ["report_id"])
    running = sa.text("status = 'running'")
    op.create_index(
        "uq_running_remediation_subject",
        "remediations",
        ["subject"],
        unique=True,
        sqlite_where=running,
        postgresql_where=running,
    )


def downgrade() -> None:
    op.drop_table("remediations")
