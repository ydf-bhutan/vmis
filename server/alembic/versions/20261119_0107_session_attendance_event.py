"""Require session attendance and registration to reference the same event."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0107"
down_revision = "20261119_0106"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_event_registration_event", "event_registrations", ["id", "event_id"]
    )
    op.add_column("event_session_attendance", sa.Column("event_id", sa.Uuid()))
    op.execute(
        "UPDATE event_session_attendance AS a SET event_id = s.event_id "
        "FROM event_sessions AS s WHERE s.id = a.event_session_id"
    )
    op.alter_column("event_session_attendance", "event_id", nullable=False)
    op.drop_constraint(
        "event_session_attendance_event_session_id_fkey",
        "event_session_attendance",
        type_="foreignkey",
    )
    op.drop_constraint(
        "event_session_attendance_registration_id_fkey",
        "event_session_attendance",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "fk_session_attendance_session_event",
        "event_session_attendance",
        "event_sessions",
        ["event_session_id", "event_id"],
        ["id", "event_id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "fk_session_attendance_registration_event",
        "event_session_attendance",
        "event_registrations",
        ["registration_id", "event_id"],
        ["id", "event_id"],
        ondelete="RESTRICT",
    )


def downgrade() -> None:
    op.drop_constraint(
        "fk_session_attendance_registration_event",
        "event_session_attendance",
        type_="foreignkey",
    )
    op.drop_constraint(
        "fk_session_attendance_session_event",
        "event_session_attendance",
        type_="foreignkey",
    )
    op.create_foreign_key(
        "event_session_attendance_event_session_id_fkey",
        "event_session_attendance",
        "event_sessions",
        ["event_session_id"],
        ["id"],
        ondelete="CASCADE",
    )
    op.create_foreign_key(
        "event_session_attendance_registration_id_fkey",
        "event_session_attendance",
        "event_registrations",
        ["registration_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.drop_column("event_session_attendance", "event_id")
    op.drop_constraint(
        "uq_event_registration_event", "event_registrations", type_="unique"
    )
