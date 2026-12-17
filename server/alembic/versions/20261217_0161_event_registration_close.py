"""Remember the deadline when event registration is closed early.

Closing registration sets the deadline to now and keeps the earlier deadline in
``registration_scheduled_closes_at`` so reopening can restore it. Existing
events have not been closed early, so the column starts empty.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0161"
down_revision = "20261217_0160"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "registration_scheduled_closes_at",
            sa.DateTime(timezone=True),
            nullable=True,
        ),
    )
    op.create_check_constraint(
        "ck_events_registration_scheduled_close",
        "events",
        "registration_scheduled_closes_at IS NULL OR "
        "registration_scheduled_closes_at > registration_closes_at",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_events_registration_scheduled_close", "events", type_="check"
    )
    op.drop_column("events", "registration_scheduled_closes_at")
