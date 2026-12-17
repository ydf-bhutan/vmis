"""Record why each event registration was allowed.

Volunteers take part through an approved volunteer application. Staff
(administrators, coordinators with a cleared assignment and custom staff roles
holding "Participate in events") may now take part without one. The basis is
captured when the place is taken so reports can count volunteers separately
without re-deriving historical roles. Every earlier registration came from an
enrolled volunteer, so existing rows take the ``VOLUNTEER`` default.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261217_0162"
down_revision = "20261217_0161"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_registrations",
        sa.Column(
            "participation_basis",
            sa.String(20),
            nullable=False,
            server_default="VOLUNTEER",
        ),
    )
    op.create_check_constraint(
        "ck_event_registrations_participation_basis",
        "event_registrations",
        "participation_basis IN ('VOLUNTEER','STAFF')",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_event_registrations_participation_basis",
        "event_registrations",
        type_="check",
    )
    op.drop_column("event_registrations", "participation_basis")
