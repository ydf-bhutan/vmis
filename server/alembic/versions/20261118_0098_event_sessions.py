"""Add daily event sessions and per-session attendance."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261118_0098"
down_revision = "20261117_0097"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_sessions",
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("session_order", sa.Integer(), nullable=False),
        sa.Column("session_date", sa.Date(), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("service_hours", sa.Numeric(6, 2), nullable=False),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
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
        sa.CheckConstraint("session_order >= 0", name="ck_event_session_order"),
        sa.CheckConstraint("end_at > start_at", name="ck_event_session_time_order"),
        sa.CheckConstraint("service_hours > 0", name="ck_event_session_hours_positive"),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("event_id", "session_date", name="uq_event_session_date"),
        sa.UniqueConstraint("id", "event_id", name="uq_event_session_identity"),
    )
    op.create_table(
        "event_session_attendance",
        sa.Column("event_session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("registration_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "attendance_status",
            sa.String(length=20),
            server_default="NOT_MARKED",
            nullable=False,
        ),
        sa.Column(
            "attendance_review_required",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
        sa.Column("check_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("check_out_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_by_user_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("review_note", sa.String(length=2000), nullable=True),
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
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
            "attendance_status IN ('NOT_MARKED','PRESENT','ABSENT')",
            name="ck_session_attendance_status",
        ),
        sa.CheckConstraint(
            "check_out_at IS NULL OR check_in_at IS NOT NULL",
            name="ck_session_checkout_requires_checkin",
        ),
        sa.CheckConstraint(
            "check_out_at IS NULL OR check_out_at >= check_in_at",
            name="ck_session_attendance_time_order",
        ),
        sa.CheckConstraint(
            "review_note IS NULL OR length(btrim(review_note)) BETWEEN 3 AND 2000",
            name="ck_session_attendance_review_note",
        ),
        sa.ForeignKeyConstraint(
            ["event_session_id"], ["event_sessions.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["registration_id"], ["event_registrations.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["updated_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "event_session_id",
            "registration_id",
            name="uq_session_attendance_registration",
        ),
    )
    op.create_index(
        "ix_event_session_attendance_registration_id",
        "event_session_attendance",
        ["registration_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_event_session_attendance_registration_id",
        table_name="event_session_attendance",
    )
    op.drop_table("event_session_attendance")
    op.drop_table("event_sessions")
