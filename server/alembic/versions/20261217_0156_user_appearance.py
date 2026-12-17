"""Store each account's display preferences."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261217_0156"
down_revision = "20261217_0155"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # NULL means the account uses the client defaults.
    op.add_column("users", sa.Column("appearance", postgresql.JSONB()))


def downgrade() -> None:
    op.drop_column("users", "appearance")
