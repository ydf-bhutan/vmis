"""Allow explicit event management grants for coordinator contributors."""

import sqlalchemy as sa

from alembic import op

revision = "20261125_0120"
down_revision = "20261124_0119"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "coordinator_service_contributions",
        sa.Column(
            "manages_event", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )


def downgrade() -> None:
    op.drop_column("coordinator_service_contributions", "manages_event")
