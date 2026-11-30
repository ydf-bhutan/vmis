"""Allow coordinator PSEA certificates after approval."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0137"
down_revision = "20261130_0136"
branch_labels = depends_on = None


def upgrade() -> None:
    op.alter_column(
        "coordinator_applications",
        "psea_certificate_file_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )


def downgrade() -> None:
    op.execute(
        """DO $$ BEGIN
          IF EXISTS (SELECT 1 FROM coordinator_applications WHERE psea_certificate_file_id IS NULL) THEN
            RAISE EXCEPTION 'Coordinator applications without PSEA certificates exist; resolve them before downgrade.';
          END IF;
        END $$"""
    )
    op.alter_column(
        "coordinator_applications",
        "psea_certificate_file_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
