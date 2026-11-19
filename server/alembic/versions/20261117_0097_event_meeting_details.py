"""Store private meeting details for virtual and hybrid events."""

import sqlalchemy as sa

from alembic import op

revision = "20261117_0097"
down_revision = "20261117_0096"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("meeting_platform", sa.String(20)))
    op.add_column("events", sa.Column("meeting_platform_name", sa.String(100)))
    op.add_column("events", sa.Column("meeting_link", sa.String(2048)))
    op.create_check_constraint(
        "ck_events_meeting_platform",
        "events",
        "meeting_platform IS NULL OR meeting_platform IN ('GOOGLE_MEET', 'ZOOM', 'OTHER')",
    )


def downgrade() -> None:
    op.drop_constraint("ck_events_meeting_platform", "events", type_="check")
    op.drop_column("events", "meeting_link")
    op.drop_column("events", "meeting_platform_name")
    op.drop_column("events", "meeting_platform")
