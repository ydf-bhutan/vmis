"""Configure certificate release per event."""

import sqlalchemy as sa

from alembic import op

revision = "20261030_0054"
down_revision = "20261030_0053"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "certificate_release_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
    )


def downgrade() -> None:
    op.drop_column("events", "certificate_release_enabled")
