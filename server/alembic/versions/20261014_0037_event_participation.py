"""Add event volunteer registrations and attendance records."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261014_0037"
down_revision = "20261014_0036"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_registrations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("events.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "volunteer_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("status", sa.String(20), nullable=False, server_default="REGISTERED"),
        sa.Column(
            "attendance_status",
            sa.String(20),
            nullable=False,
            server_default="NOT_MARKED",
        ),
        sa.Column(
            "registered_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("cancelled_at", sa.DateTime(timezone=True)),
        sa.Column("check_in_at", sa.DateTime(timezone=True)),
        sa.Column("check_out_at", sa.DateTime(timezone=True)),
        sa.Column(
            "attendance_updated_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('REGISTERED','CANCELLED')",
            name="ck_event_registrations_status",
        ),
        sa.CheckConstraint(
            "attendance_status IN ('NOT_MARKED','PRESENT','ABSENT')",
            name="ck_event_registrations_attendance_status",
        ),
        sa.CheckConstraint(
            "check_out_at IS NULL OR check_in_at IS NOT NULL",
            name="ck_event_registrations_checkout_requires_checkin",
        ),
        sa.UniqueConstraint(
            "event_id",
            "volunteer_user_id",
            name="uq_event_registrations_event_volunteer",
        ),
    )
    op.create_index(
        "ix_event_registrations_event_id",
        "event_registrations",
        ["event_id"],
    )
    op.create_index(
        "ix_event_registrations_volunteer_user_id",
        "event_registrations",
        ["volunteer_user_id"],
    )
    op.create_index(
        "ix_event_registrations_event_status",
        "event_registrations",
        ["event_id", "status"],
    )


def downgrade() -> None:
    op.drop_table("event_registrations")
