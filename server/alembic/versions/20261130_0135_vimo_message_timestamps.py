"""Store submission and reply times for new Vimo messages."""

import sqlalchemy as sa

from alembic import op

revision = "20261130_0135"
down_revision = "20261130_0134"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "assistant_conversation_turns",
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "assistant_conversation_turns",
        sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("assistant_conversation_turns", "answered_at")
    op.drop_column("assistant_conversation_turns", "submitted_at")
