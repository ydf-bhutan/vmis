"""Remove the editable code from locations.

Location types retain their separate system codes. Existing location codes are
discarded when this migration is applied.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261023_0046"
down_revision = "20261015_0045"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_column("locations", "code")


def downgrade() -> None:
    op.add_column("locations", sa.Column("code", sa.String(length=100), nullable=True))
