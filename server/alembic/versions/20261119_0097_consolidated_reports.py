"""Store Dzongkhag consolidated reports and their source event reports."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0097"
down_revision = "20261118_0096"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "consolidated_reports",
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
            "dzongkhag_id",
            sa.Uuid(),
            sa.ForeignKey("locations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "submitted_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("date_from", sa.Date(), nullable=False),
        sa.Column("date_to", sa.Date(), nullable=False),
        sa.Column("activities", sa.Text(), server_default="", nullable=False),
        sa.Column("achievements", sa.Text(), server_default="", nullable=False),
        sa.Column("challenges", sa.Text(), server_default="", nullable=False),
        sa.Column("recommendations", sa.Text(), server_default="", nullable=False),
        sa.Column("remarks", sa.Text(), server_default="", nullable=False),
        sa.Column("status", sa.String(20), server_default="DRAFT", nullable=False),
        sa.Column("review_comment", sa.Text(), nullable=True),
        sa.Column(
            "reviewed_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "date_from <= date_to", name="ck_consolidated_reports_period"
        ),
        sa.CheckConstraint(
            "char_length(btrim(title)) BETWEEN 1 AND 200",
            name="ck_consolidated_reports_title",
        ),
        sa.CheckConstraint(
            "status IN ('DRAFT','SUBMITTED','RETURNED','APPROVED')",
            name="ck_consolidated_reports_status",
        ),
    )
    op.create_index(
        "uq_dzongkhag_report_period",
        "consolidated_reports",
        ["dzongkhag_id", "date_from", "date_to"],
        unique=True,
    )
    op.create_table(
        "consolidated_report_sources",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "consolidated_report_id",
            sa.Uuid(),
            sa.ForeignKey("consolidated_reports.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "event_report_id",
            sa.Uuid(),
            sa.ForeignKey("event_reports.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "consolidated_report_id",
            "event_report_id",
            name="uq_consolidated_report_event_report",
        ),
    )
    op.create_index(
        "ix_consolidated_report_sources_event_report",
        "consolidated_report_sources",
        ["event_report_id"],
    )


def downgrade() -> None:
    op.drop_table("consolidated_report_sources")
    op.drop_index("uq_dzongkhag_report_period", table_name="consolidated_reports")
    op.drop_table("consolidated_reports")
