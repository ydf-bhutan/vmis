"""Track failed compaction retries on the conversation."""

import sqlalchemy as sa

from alembic import op

revision = "20261129_0132"
down_revision = "20261129_0131"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "assistant_conversations",
        sa.Column("compaction_retry_after", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("assistant_conversations", "compaction_retry_after")
