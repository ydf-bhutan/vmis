"""Add volunteer saved events."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261014_0041"
down_revision = "20261014_0040"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_saved_events",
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
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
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
        sa.UniqueConstraint(
            "event_id", "volunteer_user_id", name="uq_event_saved_event_volunteer"
        ),
    )
    op.create_index(
        "ix_event_saved_events_event_id", "event_saved_events", ["event_id"]
    )
    op.create_index(
        "ix_event_saved_events_volunteer_user_id",
        "event_saved_events",
        ["volunteer_user_id"],
    )
    op.create_index(
        "ix_event_saved_volunteer_created",
        "event_saved_events",
        ["volunteer_user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_event_saved_volunteer_created", table_name="event_saved_events")
    op.drop_index(
        "ix_event_saved_events_volunteer_user_id", table_name="event_saved_events"
    )
    op.drop_index("ix_event_saved_events_event_id", table_name="event_saved_events")
    op.drop_table("event_saved_events")
