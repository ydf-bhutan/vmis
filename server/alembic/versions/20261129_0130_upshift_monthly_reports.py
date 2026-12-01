"""Persist monthly UPSHIFT evidence and report fields."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261129_0130"
down_revision = "20261129_0129"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "upshift_monthly_reports",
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
        sa.Column("month", sa.Date(), nullable=False),
        sa.Column("version", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "created_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("content", JSONB(), nullable=False),
        sa.UniqueConstraint("organization_id", "month", name="uq_upshift_report_month"),
        sa.CheckConstraint(
            "extract(day FROM month) = 1", name="ck_upshift_report_month"
        ),
    )


def downgrade() -> None:
    op.drop_table("upshift_monthly_reports")
