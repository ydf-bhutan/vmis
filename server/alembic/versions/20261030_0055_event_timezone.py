"""Persist the time zone used to schedule each event."""

import sqlalchemy as sa

from alembic import op

revision = "20261030_0055"
down_revision = "20261030_0054"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "timezone_name",
            sa.String(length=64),
            nullable=False,
            server_default="Asia/Thimphu",
        ),
    )


def downgrade() -> None:
    op.drop_column("events", "timezone_name")
