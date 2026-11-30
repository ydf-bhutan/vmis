"""Add FIFO waitlist registrations for events."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0135"
down_revision = "20261130_0134"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_registrations",
        sa.Column("waitlisted_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.drop_constraint(
        "ck_event_registrations_status", "event_registrations", type_="check"
    )
    op.create_check_constraint(
        "ck_event_registrations_status",
        "event_registrations",
        "status IN ('REGISTERED','WAITLISTED','CANCELLED')",
    )
    op.create_index(
        "ix_event_registrations_waitlist",
        "event_registrations",
        ["event_id", "waitlisted_at", "id"],
        postgresql_where=sa.text("status = 'WAITLISTED'"),
    )


def downgrade() -> None:
    has_waitlist_entries = (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT EXISTS (SELECT 1 FROM event_registrations WHERE status = 'WAITLISTED')"
            )
        )
        .scalar()
    )
    if has_waitlist_entries:
        raise RuntimeError(
            "Remove or resolve waitlist registrations before downgrading this migration"
        )
    op.drop_index("ix_event_registrations_waitlist", table_name="event_registrations")
    op.drop_constraint(
        "ck_event_registrations_status", "event_registrations", type_="check"
    )
    op.create_check_constraint(
        "ck_event_registrations_status",
        "event_registrations",
        "status IN ('REGISTERED','CANCELLED')",
    )
    op.drop_column("event_registrations", "waitlisted_at")
