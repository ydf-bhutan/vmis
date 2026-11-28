"""Indexes for bounded notification/outbox retention without full history scans."""

import sqlalchemy as sa

from alembic import op

revision = "20261008_0022"
down_revision = "20261008_0021"
branch_labels = depends_on = None


def upgrade():
    op.create_index(
        "ix_notification_messages_retention", "notification_messages", ["created_at"]
    )
    op.create_index(
        "ix_notification_receipts_retention", "notification_receipts", ["created_at"]
    )
    op.create_index(
        "ix_workflow_events_retention",
        "workflow_events",
        ["created_at"],
        postgresql_where=sa.text("processed_at IS NOT NULL"),
    )


def downgrade():
    op.drop_index("ix_workflow_events_retention", table_name="workflow_events")
    op.drop_index(
        "ix_notification_receipts_retention", table_name="notification_receipts"
    )
    op.drop_index(
        "ix_notification_messages_retention", table_name="notification_messages"
    )
