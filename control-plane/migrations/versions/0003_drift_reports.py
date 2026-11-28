"""Store append-only drift evaluation reports."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(JSONB(), "postgresql")
    op.create_table(
        "drift_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("sources", json_type, nullable=False),
        sa.Column("counts", json_type, nullable=False),
        sa.Column("report", json_type, nullable=False),
    )


def downgrade() -> None:
    op.drop_table("drift_reports")
