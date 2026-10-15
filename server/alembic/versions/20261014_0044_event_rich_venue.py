"""Allow formatted event venue text.

Revision ID: 20261014_0044
Revises: 20261014_0043
"""

import sqlalchemy as sa

from alembic import op

revision = "20261014_0044"
down_revision = "20261014_0043"
branch_labels = depends_on = None


def upgrade() -> None:
    op.alter_column(
        "events",
        "venue_name",
        existing_type=sa.String(length=255),
        type_=sa.Text(),
        existing_nullable=True,
    )


def downgrade() -> None:
    op.alter_column(
        "events",
        "venue_name",
        existing_type=sa.Text(),
        type_=sa.String(length=255),
        existing_nullable=True,
    )
