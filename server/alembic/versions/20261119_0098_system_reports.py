"""Store editable Administrator conclusions and generated data snapshots."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261119_0098"
down_revision = "20261119_0097"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "system_reports",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column("period", sa.String(20), nullable=False),
        sa.Column("conclusions", sa.Text(), server_default="", nullable=False),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("date_from <= date_to", name="ck_system_reports_period"),
        sa.CheckConstraint(
            "char_length(btrim(title)) BETWEEN 1 AND 200",
            name="ck_system_reports_title",
        ),
        sa.CheckConstraint(
            "period IN ('daily','weekly','monthly','yearly')",
            name="ck_system_reports_period_type",
        ),
    )
    op.create_index("ix_system_reports_updated_at", "system_reports", ["updated_at"])


def downgrade() -> None:
    op.drop_index("ix_system_reports_updated_at", table_name="system_reports")
    op.drop_table("system_reports")
