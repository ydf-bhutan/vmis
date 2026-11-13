"""Track volunteer badge celebrations shown to each account."""

import sqlalchemy as sa

from alembic import op

revision = "20261112_0090_event"
down_revision = "20261112_0089_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "volunteer_awards",
        sa.Column("celebration_seen_at", sa.DateTime(timezone=True), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("volunteer_awards", "celebration_seen_at")
