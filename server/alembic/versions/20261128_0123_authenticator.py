"""Store encrypted authenticator credentials and replay state per account."""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

from alembic import op

revision = "20261128_0123"
down_revision = "20261125_0122"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("authenticator", JSONB(none_as_null=True)))


def downgrade() -> None:
    users = sa.table("users", sa.column("authenticator"))
    if (
        op.get_bind()
        .execute(
            sa.select(sa.literal(1))
            .select_from(users)
            .where(users.c.authenticator.is_not(None))
            .limit(1)
        )
        .first()
    ):
        raise RuntimeError(
            "Refusing to downgrade while authenticator apps are enrolled"
        )
    op.drop_column("users", "authenticator")
