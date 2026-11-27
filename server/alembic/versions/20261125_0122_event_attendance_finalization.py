"""Record completed attendance finalization and index certificates by event."""

import sqlalchemy as sa

from alembic import op

revision = "20261125_0122"
down_revision = "20261125_0121"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "events", sa.Column("attendance_finalized_at", sa.DateTime(timezone=True))
    )
    op.create_index(
        "ix_event_certificates_event_id", "event_certificates", ["event_id"]
    )
    op.create_index(
        "ix_events_attendance_due",
        "events",
        ["end_at", "id"],
        postgresql_where=sa.text(
            "attendance_finalized_at IS NULL AND published_at IS NOT NULL "
            "AND cancelled_at IS NULL AND status IN ('OPEN', 'COMPLETED')"
        ),
    )


def downgrade() -> None:
    op.drop_index("ix_events_attendance_due", table_name="events")
    op.drop_index("ix_event_certificates_event_id", table_name="event_certificates")
    op.drop_column("events", "attendance_finalized_at")
