"""Record optional applicant-reported organization affiliation."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0103"
down_revision = "20261117_0102"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "coordinator_applications",
        sa.Column("organization_affiliation_confirmed", sa.Boolean(), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("coordinator_applications", "organization_affiliation_confirmed")
