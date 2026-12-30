"""Let a browser that missed its new refresh cookie ask for it again."""

import sqlalchemy as sa

from alembic import op

revision = "20261230_0177"
down_revision = "20261229_0176"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("auth_sessions", sa.Column("previous_token_hash", sa.String(64)))
    op.add_column("auth_sessions", sa.Column("rotated_at", sa.DateTime(timezone=True)))
    op.create_index(
        "ix_auth_sessions_previous_token_hash",
        "auth_sessions",
        ["previous_token_hash"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_auth_sessions_previous_token_hash", table_name="auth_sessions")
    op.drop_column("auth_sessions", "rotated_at")
    op.drop_column("auth_sessions", "previous_token_hash")
