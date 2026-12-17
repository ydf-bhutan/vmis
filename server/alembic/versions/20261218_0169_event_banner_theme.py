"""Store the built-in banner theme chosen for an event."""

import sqlalchemy as sa

from alembic import op

revision = "20261218_0169"
down_revision = "20261218_0168"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "events", sa.Column("banner_theme", sa.String(length=40), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("events", "banner_theme")
