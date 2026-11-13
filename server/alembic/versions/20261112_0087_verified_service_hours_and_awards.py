"""Add verified service hours and automatic volunteer badge awards."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261112_0087_event"
down_revision = "20261106_0086_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "service_hour_records",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("registration_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("event_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("volunteer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("hours", sa.Numeric(8, 2), nullable=False),
        sa.Column("source", sa.String(length=20), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("submitted_by_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("reviewed_by_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("reviewed_at", sa.DateTime(timezone=True)),
        sa.Column("review_note", sa.String(length=2000)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("hours > 0", name="ck_service_hour_positive"),
        sa.CheckConstraint(
            "source IN ('CHECK_IN_OUT','MANUAL')", name="ck_service_hour_source"
        ),
        sa.CheckConstraint(
            "status IN ('PENDING','VERIFIED','REJECTED')",
            name="ck_service_hour_status",
        ),
        sa.CheckConstraint(
            "(status = 'PENDING' AND reviewed_at IS NULL AND reviewed_by_user_id IS NULL) OR (status <> 'PENDING' AND reviewed_at IS NOT NULL)",
            name="ck_service_hour_review_state",
        ),
        sa.ForeignKeyConstraint(
            ["registration_id"], ["event_registrations.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(["event_id"], ["events.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(
            ["volunteer_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("registration_id", name="uq_service_hour_registration"),
    )
    op.create_index(
        "ix_service_hour_volunteer_status",
        "service_hour_records",
        ["volunteer_user_id", "status"],
    )
    op.create_index(
        "ix_service_hour_event_status",
        "service_hour_records",
        ["event_id", "status"],
    )
    op.create_table(
        "service_hour_actions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column(
            "service_hour_record_id", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("actor_user_id", postgresql.UUID(as_uuid=True)),
        sa.Column("action", sa.String(length=30), nullable=False),
        sa.Column("hours", sa.Numeric(8, 2), nullable=False),
        sa.Column("note", sa.String(length=2000)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "action IN ('SUBMITTED','MANUAL_SUBMITTED','VERIFIED','REJECTED')",
            name="ck_service_hour_action",
        ),
        sa.ForeignKeyConstraint(
            ["service_hour_record_id"],
            ["service_hour_records.id"],
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(["actor_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_service_hour_action_record",
        "service_hour_actions",
        ["service_hour_record_id", "created_at"],
    )
    op.create_table(
        "volunteer_awards",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            server_default=sa.text("gen_random_uuid()"),
            nullable=False,
        ),
        sa.Column("volunteer_user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("recognition_rule_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("verified_hours_at_award", sa.Numeric(10, 2), nullable=False),
        sa.Column("threshold_at_award", sa.Numeric(10, 2), nullable=False),
        sa.Column(
            "awarded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["volunteer_user_id"], ["users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["recognition_rule_id"], ["recognition_rules.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "volunteer_user_id",
            "recognition_rule_id",
            name="uq_volunteer_award_rule",
        ),
    )
    op.create_index(
        "ix_volunteer_award_user",
        "volunteer_awards",
        ["volunteer_user_id", "awarded_at"],
    )

    op.execute(
        sa.text(
            """
            UPDATE permissions
            SET is_active = TRUE, category = 'Events'
            WHERE code IN ('hours.read', 'hours.verify')
            """
        )
    )
    op.execute(
        sa.text(
            """
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles AS r
            CROSS JOIN permissions AS p
            WHERE r.code IN (
                'ADMIN', 'VOLUNTEER', 'COORDINATOR',
                'CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR'
            )
              AND (
                p.code = 'hours.read'
                OR (p.code = 'hours.verify' AND r.code <> 'VOLUNTEER')
              )
            ON CONFLICT DO NOTHING
            """
        )
    )

    op.execute(
        sa.text(
            """
            INSERT INTO service_hour_records (
                id, registration_id, event_id, volunteer_user_id, hours,
                source, status, submitted_by_user_id, submitted_at,
                reviewed_by_user_id, reviewed_at, review_note, created_at, updated_at
            )
            SELECT
                gen_random_uuid(), r.id, r.event_id, r.volunteer_user_id,
                round((extract(epoch FROM (r.check_out_at - r.check_in_at)) / 3600)::numeric, 2),
                'CHECK_IN_OUT', 'VERIFIED',
                coalesce(r.attendance_updated_by_user_id, r.volunteer_user_id),
                now(), coalesce(r.attendance_updated_by_user_id, r.volunteer_user_id),
                now(), 'Automatically verified from recorded check-in and check-out times.', now(), now()
            FROM event_registrations AS r
            JOIN events AS e ON e.id = r.event_id
            WHERE r.status = 'REGISTERED'
              AND r.attendance_status = 'PRESENT'
              AND r.check_in_at IS NOT NULL
              AND r.check_out_at IS NOT NULL
              AND e.cancelled_at IS NULL
              AND round((extract(epoch FROM (r.check_out_at - r.check_in_at)) / 3600)::numeric, 2) > 0
            ON CONFLICT (registration_id) DO NOTHING
            """
        )
    )
    op.execute(
        sa.text(
            """
            INSERT INTO service_hour_actions (
                id, service_hour_record_id, actor_user_id, action, hours, note, created_at
            )
            SELECT gen_random_uuid(), id, submitted_by_user_id,
                   'VERIFIED', hours, 'Automatically verified from recorded check-in and check-out times.', now()
            FROM service_hour_records
            """
        )
    )


def downgrade() -> None:
    connection = op.get_bind()
    has_records = connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM service_hour_records) OR EXISTS (SELECT 1 FROM volunteer_awards)"
        )
    )
    if has_records:
        raise RuntimeError(
            "Cannot downgrade while service hour or volunteer award records exist"
        )
    op.drop_index("ix_volunteer_award_user", table_name="volunteer_awards")
    op.drop_table("volunteer_awards")
    op.drop_index("ix_service_hour_action_record", table_name="service_hour_actions")
    op.drop_table("service_hour_actions")
    op.drop_index("ix_service_hour_event_status", table_name="service_hour_records")
    op.drop_index("ix_service_hour_volunteer_status", table_name="service_hour_records")
    op.drop_table("service_hour_records")
    op.execute(
        sa.text(
            "UPDATE permissions SET is_active = FALSE, category = 'Unavailable features' WHERE code IN ('hours.read', 'hours.verify')"
        )
    )
