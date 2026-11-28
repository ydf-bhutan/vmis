"""Require coordinator documents and remove application experience."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0104"
down_revision = "20261119_0103"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""DO $$ BEGIN
      IF EXISTS (SELECT 1 FROM coordinator_applications WHERE supporting_file_id IS NULL OR psea_certificate_file_id IS NULL) THEN
        RAISE EXCEPTION 'Coordinator applications without both required documents exist. Resolve these records before upgrading.';
      END IF;
    END $$""")
    op.alter_column(
        "coordinator_applications",
        "supporting_file_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
    op.alter_column(
        "coordinator_applications",
        "psea_certificate_file_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
    op.drop_column("coordinator_applications", "experience")


def downgrade() -> None:
    op.add_column(
        "coordinator_applications", sa.Column("experience", sa.Text(), nullable=True)
    )
    op.alter_column(
        "coordinator_applications",
        "supporting_file_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )
    op.alter_column(
        "coordinator_applications",
        "psea_certificate_file_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )
