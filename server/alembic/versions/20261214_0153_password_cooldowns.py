"""Persist password failure recency and cooldown escalation."""

import sqlalchemy as sa

from alembic import op

revision = "20261214_0153"
down_revision = "20261213_0152"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("password_last_failed_at", sa.DateTime(timezone=True))
    )
    op.add_column(
        "users",
        sa.Column(
            "password_cooldown_level", sa.Integer(), server_default="0", nullable=False
        ),
    )


def downgrade() -> None:
    op.drop_column("users", "password_cooldown_level")
    op.drop_column("users", "password_last_failed_at")
