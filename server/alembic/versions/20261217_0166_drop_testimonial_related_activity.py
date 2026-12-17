"""Remove the free-text related activity from testimonials.

The field was optional typed text that matched nothing else in the system, so
it could not be grouped or reported on. Dropping it deletes whatever values
were entered; the downgrade restores an empty column, not the old values.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0166"
down_revision = "20261217_0165"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_testimonials_related_activity", "testimonials")
    op.drop_column("testimonials", "related_activity")


def downgrade() -> None:
    op.add_column("testimonials", sa.Column("related_activity", sa.String(200)))
    op.create_check_constraint(
        "ck_testimonials_related_activity",
        "testimonials",
        "related_activity IS NULL OR length(btrim(related_activity)) BETWEEN 1 AND 200",
    )
