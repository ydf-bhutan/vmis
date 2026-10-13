"""Add allowance amount and payment basis to events."""

import sqlalchemy as sa

from alembic import op

revision = "20261011_0025"
down_revision = "20261009_0024"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("allowance_amount", sa.Numeric(10, 2)))
    op.add_column("events", sa.Column("allowance_payment_basis", sa.String(20)))
    op.create_check_constraint(
        "ck_events_allowance_amount_positive",
        "events",
        "allowance_amount IS NULL OR allowance_amount > 0",
    )
    op.create_check_constraint(
        "ck_events_allowance_payment_basis",
        "events",
        "allowance_payment_basis IS NULL OR allowance_payment_basis IN ('FIXED_AMOUNT','PER_DAY','PER_HOUR')",
    )
    op.create_check_constraint(
        "ck_events_allowance_disabled_details",
        "events",
        "allowance_provided OR (allowance_amount IS NULL AND allowance_payment_basis IS NULL)",
    )


def downgrade() -> None:
    op.drop_constraint("ck_events_allowance_disabled_details", "events", type_="check")
    op.drop_constraint("ck_events_allowance_payment_basis", "events", type_="check")
    op.drop_constraint("ck_events_allowance_amount_positive", "events", type_="check")
    op.drop_column("events", "allowance_payment_basis")
    op.drop_column("events", "allowance_amount")
