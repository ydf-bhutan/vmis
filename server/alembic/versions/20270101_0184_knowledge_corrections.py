"""Let people correct the text that was read from a file."""

import sqlalchemy as sa

from alembic import op

revision = "20270101_0184"
down_revision = "20270101_0183"
branch_labels = depends_on = None

TABLE = "knowledge_versions"
CONSTRAINT = "ck_knowledge_versions_correction"
FOREIGN_KEY = "fk_knowledge_versions_original"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("original_version_id", sa.Uuid()))
    op.create_foreign_key(
        FOREIGN_KEY, TABLE, TABLE, ["original_version_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index(
        "ix_knowledge_versions_original_version_id", TABLE, ["original_version_id"]
    )
    op.create_check_constraint(
        CONSTRAINT, TABLE, "original_version_id IS NULL OR source_text IS NOT NULL"
    )


def downgrade() -> None:
    # Corrections stay as text, but no longer know the file they came from.
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.drop_index("ix_knowledge_versions_original_version_id", TABLE)
    op.drop_constraint(FOREIGN_KEY, TABLE, type_="foreignkey")
    op.drop_column(TABLE, "original_version_id")
