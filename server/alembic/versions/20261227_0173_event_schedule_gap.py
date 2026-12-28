"""Configure the minimum same-day gap between event commitments."""

import sqlalchemy as sa

from alembic import op

revision = "20261227_0173"
down_revision = "20261224_0172"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_settings",
        sa.Column(
            "minimum_gap_minutes", sa.Integer(), nullable=False, server_default="60"
        ),
    )
    op.create_check_constraint(
        "ck_event_settings_gap",
        "event_settings",
        "minimum_gap_minutes BETWEEN 0 AND 1440",
    )


def downgrade() -> None:
    op.drop_constraint("ck_event_settings_gap", "event_settings", type_="check")
    op.drop_column("event_settings", "minimum_gap_minutes")
