"""Let a failing workflow event wait between retries instead of blocking others."""

import sqlalchemy as sa

from alembic import op

revision = "20261229_0176"
down_revision = "20261228_0175"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "workflow_events",
        sa.Column(
            "dispatch_attempts", sa.Integer(), nullable=False, server_default="0"
        ),
    )
    op.add_column(
        "workflow_events",
        sa.Column("dispatch_retry_at", sa.DateTime(timezone=True)),
    )


def downgrade() -> None:
    op.drop_column("workflow_events", "dispatch_retry_at")
    op.drop_column("workflow_events", "dispatch_attempts")
