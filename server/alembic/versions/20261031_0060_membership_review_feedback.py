"""Keep membership review feedback for owner follow-up."""

import sqlalchemy as sa

from alembic import op

revision = "20261031_0060"
down_revision = "20261031_0059"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "organization_memberships",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "organization_memberships",
        sa.Column("review_comment", sa.String(2000), nullable=True),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restoring the verified backup is required; membership review feedback must be retained."
    )
