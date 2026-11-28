"""Track coordinator roles created by assignment workflows."""

import sqlalchemy as sa

from alembic import op

revision = "20261117_0099"
down_revision = "20261117_0098"
branch_labels = depends_on = None


def upgrade() -> None:
    # Existing role provenance is unknown, so preserve those grants.
    op.add_column(
        "user_roles",
        sa.Column(
            "granted_by_assignment",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )


def downgrade() -> None:
    op.drop_column("user_roles", "granted_by_assignment")
