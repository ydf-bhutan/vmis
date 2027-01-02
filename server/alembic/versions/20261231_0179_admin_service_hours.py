"""Let administrators choose whether admins earn service hours and badges."""

import sqlalchemy as sa

from alembic import op

revision = "20261231_0179"
down_revision = "20261230_0178"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_settings",
        sa.Column(
            "admins_earn_service_hours",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("event_settings", "admins_earn_service_hours")
