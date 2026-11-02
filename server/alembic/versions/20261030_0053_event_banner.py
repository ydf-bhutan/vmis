"""Add an optional private banner image to events."""

import sqlalchemy as sa

from alembic import op

revision = "20261030_0053"
down_revision = "20261030_0052"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column("banner_file_id", sa.Uuid(), nullable=True),
    )
    op.create_foreign_key(
        "fk_events_banner_file_id_files",
        "events",
        "files",
        ["banner_file_id"],
        ["id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint("fk_events_banner_file_id_files", "events", type_="foreignkey")
    op.drop_column("events", "banner_file_id")
