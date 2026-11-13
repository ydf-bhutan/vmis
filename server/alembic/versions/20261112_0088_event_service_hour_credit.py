"""Store the service-hour credit defined by each event."""

import sqlalchemy as sa
from alembic import op

revision = "20261112_0088_event"
down_revision = "20261112_0087_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("events", sa.Column("service_hours", sa.Numeric(6, 2)))
    op.create_check_constraint(
        "ck_events_service_hours_positive",
        "events",
        "service_hours IS NULL OR service_hours > 0",
    )
    op.drop_constraint(
        "ck_service_hour_source", "service_hour_records", type_="check"
    )
    op.create_check_constraint(
        "ck_service_hour_source",
        "service_hour_records",
        "source IN ('EVENT_CREDIT','CHECK_IN_OUT','MANUAL')",
    )
def downgrade() -> None:
    connection = op.get_bind()
    has_event_credits = connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM service_hour_records WHERE source = 'EVENT_CREDIT')"
        )
    )
    has_configured_hours = connection.scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM events WHERE service_hours IS NOT NULL)")
    )
    if has_event_credits or has_configured_hours:
        raise RuntimeError(
            "Cannot downgrade while events or hour records use event service-hour credits"
        )
    op.drop_constraint("ck_service_hour_source", "service_hour_records", type_="check")
    op.create_check_constraint(
        "ck_service_hour_source",
        "service_hour_records",
        "source IN ('CHECK_IN_OUT','MANUAL')",
    )
    op.drop_constraint("ck_events_service_hours_positive", "events", type_="check")
    op.drop_column("events", "service_hours")
