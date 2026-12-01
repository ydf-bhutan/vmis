"""Allow coordinator applications before a PSEA certificate is submitted."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0137"
down_revision = "20261201_0136"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column(
        "coordinator_applications",
        "psea_certificate_file_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "coordinator_applications",
        "psea_certificate_file_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
