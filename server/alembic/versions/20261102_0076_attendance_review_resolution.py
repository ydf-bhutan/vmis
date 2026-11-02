"""Remember resolved attendance reviews."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0076"
down_revision = "20261102_0075"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_registrations",
        sa.Column(
            "attendance_review_resolved",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("event_registrations", "attendance_review_resolved")
