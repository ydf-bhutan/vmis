"""Persist an optional limit for ranked selection waitlists."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0136"
down_revision = "20261130_0135"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "shortlist_selection_runs", sa.Column("waitlist_capacity", sa.Integer())
    )
    op.create_check_constraint(
        "ck_shortlist_selection_waitlist_capacity",
        "shortlist_selection_runs",
        "waitlist_capacity IS NULL OR (method = 'ranked' AND waitlist_capacity BETWEEN 0 AND 5000)",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_shortlist_selection_waitlist_capacity",
        "shortlist_selection_runs",
        type_="check",
    )
    op.drop_column("shortlist_selection_runs", "waitlist_capacity")
