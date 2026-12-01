"""Persist school-level Y-VIA period reports and their submitted evidence."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261129_0128"
down_revision = "20261129_0127"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "yvia_period_reports",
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
            "organization_id",
            sa.Uuid(),
            sa.ForeignKey("organizations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column("status", sa.String(24), server_default="DRAFT", nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("narrative", JSONB(), nullable=False),
        sa.Column("snapshot", JSONB(), nullable=True),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.UniqueConstraint(
            "organization_id", "date_from", "date_to", name="uq_yvia_report_period"
        ),
        sa.CheckConstraint("date_from <= date_to", name="ck_yvia_report_dates"),
        sa.CheckConstraint(
            "status IN ('DRAFT','DZONGKHAG_REVIEW','ADMIN_REVIEW','RETURNED','APPROVED')",
            name="ck_yvia_report_status",
        ),
    )


def downgrade() -> None:
    op.drop_table("yvia_period_reports")
