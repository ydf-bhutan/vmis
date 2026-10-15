"""Add volunteer feedback for events they attended."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261014_0040"
down_revision = "20261014_0039"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_feedback",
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
        sa.Column("content", sa.String(2000), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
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
        sa.CheckConstraint(
            "length(btrim(content)) BETWEEN 1 AND 2000",
            name="ck_event_feedback_content",
        ),
        sa.UniqueConstraint(
            "event_id", "volunteer_user_id", name="uq_event_feedback_event_volunteer"
        ),
    )
    op.create_index("ix_event_feedback_event_id", "event_feedback", ["event_id"])
    op.create_index(
        "ix_event_feedback_volunteer_user_id", "event_feedback", ["volunteer_user_id"]
    )
    op.create_index(
        "ix_event_feedback_event_submitted",
        "event_feedback",
        ["event_id", "submitted_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_event_feedback_event_submitted", table_name="event_feedback")
    op.drop_index("ix_event_feedback_volunteer_user_id", table_name="event_feedback")
    op.drop_index("ix_event_feedback_event_id", table_name="event_feedback")
    op.drop_table("event_feedback")
