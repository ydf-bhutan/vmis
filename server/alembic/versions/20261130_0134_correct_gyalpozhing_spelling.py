"""Correct Gyalpozhing location spelling."""

import sqlalchemy as sa

from alembic import op

revision = "20261130_0134"
down_revision = "20261130_0133"
branch_labels = depends_on = None


def upgrade() -> None:
    locations = sa.table("locations", sa.column("name", sa.String()))
    op.execute(
        locations.update()
        .where(locations.c.name == "Gyalpoizhing Wangling")
        .values(name="Gyalpozhing Wangling")
    )
    op.execute(
        locations.update()
        .where(locations.c.name == "Gyalposhing Satsangsa")
        .values(name="Gyalpozhing Satsangsa")
    )


def downgrade() -> None:
    locations = sa.table("locations", sa.column("name", sa.String()))
    op.execute(
        locations.update()
        .where(locations.c.name == "Gyalpozhing Wangling")
        .values(name="Gyalpoizhing Wangling")
    )
    op.execute(
        locations.update()
        .where(locations.c.name == "Gyalpozhing Satsangsa")
        .values(name="Gyalposhing Satsangsa")
    )
