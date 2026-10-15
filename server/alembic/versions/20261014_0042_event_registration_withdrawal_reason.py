"""Store the volunteer's reason when withdrawing from an event."""

import sqlalchemy as sa

from alembic import op

revision = "20261014_0042"
down_revision = "20261014_0041"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_registrations",
        sa.Column("cancellation_reason", sa.String(length=2000), nullable=True),
    )
    op.create_check_constraint(
        "ck_event_registrations_cancellation_reason_length",
        "event_registrations",
        "cancellation_reason IS NULL OR length(btrim(cancellation_reason)) BETWEEN 3 AND 2000",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_event_registrations_cancellation_reason_length",
        "event_registrations",
        type_="check",
    )
    op.drop_column("event_registrations", "cancellation_reason")
