"""Ensure permission categories exist in older framework databases.

Revision ID: 20261008_0011a
Revises: 20261005_0011
"""

from alembic import op

revision = "20261008_0011a"
down_revision = "20261005_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "ALTER TABLE permissions ADD COLUMN IF NOT EXISTS "
        "category VARCHAR(100) NOT NULL DEFAULT 'Other'"
    )
    op.alter_column("permissions", "category", server_default=None)


def downgrade() -> None:
    # Other modules still need this column, including before the SDG upgrade.
    pass
