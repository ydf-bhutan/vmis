"""Store Vimo limits, request identities and paid inference reservations."""

import sqlalchemy as sa

from alembic import op

revision = "20261130_0133"
down_revision = "20261129_0132"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("assistant_settings", sa.Column("daily_request_limit", sa.Integer()))
    op.add_column("assistant_settings", sa.Column("monthly_budget_cents", sa.Integer()))
    op.create_table(
        "assistant_daily_usage",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("day", sa.Date(), primary_key=True),
        sa.Column("requests", sa.Integer(), nullable=False),
    )
    op.create_table(
        "assistant_operations",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("operation", sa.String(24), primary_key=True),
        sa.Column("request_id", sa.Uuid(), primary_key=True),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished", sa.Boolean(), nullable=False),
    )
    op.create_table(
        "assistant_monthly_spend",
        sa.Column("month", sa.Date(), primary_key=True),
        sa.Column("committed_micros", sa.BigInteger(), nullable=False),
    )
    op.create_table(
        "assistant_spend_reservations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "month",
            sa.Date(),
            sa.ForeignKey("assistant_monthly_spend.month"),
            nullable=False,
        ),
        sa.Column("reserved_micros", sa.BigInteger(), nullable=False),
        sa.Column("settled_micros", sa.BigInteger()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_assistant_spend_reservations_month",
        "assistant_spend_reservations",
        ["month"],
    )


def downgrade() -> None:
    op.drop_table("assistant_spend_reservations")
    op.drop_table("assistant_monthly_spend")
    op.drop_table("assistant_operations")
    op.drop_table("assistant_daily_usage")
    op.drop_column("assistant_settings", "monthly_budget_cents")
    op.drop_column("assistant_settings", "daily_request_limit")
