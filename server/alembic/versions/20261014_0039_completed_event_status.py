"""Allow COMPLETED as a persisted event status."""

import sqlalchemy as sa

from alembic import op

revision = "20261014_0039"
down_revision = "20261014_0038"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_events_status", "events", type_="check")
    op.create_check_constraint(
        "ck_events_status",
        "events",
        "status IN ('DRAFT','PENDING_APPROVAL','OPEN','REJECTED','COMPLETED','CANCELLED','ARCHIVED')",
    )


def downgrade() -> None:
    op.execute(
        sa.text(
            "UPDATE events SET status = 'OPEN', completed_at = NULL "
            "WHERE status = 'COMPLETED'"
        )
    )
    op.drop_constraint("ck_events_status", "events", type_="check")
    op.create_check_constraint(
        "ck_events_status",
        "events",
        "status IN ('DRAFT','PENDING_APPROVAL','OPEN','REJECTED','CANCELLED','ARCHIVED')",
    )
