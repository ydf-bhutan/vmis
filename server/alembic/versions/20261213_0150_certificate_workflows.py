"""Record badge certificate entitlements and approved event issuances."""

import sqlalchemy as sa

from alembic import op

revision = "20261213_0150"
down_revision = "20261213_0149"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "recognition_rules",
        sa.Column(
            "award_certificate_when_earned",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )
    op.add_column(
        "volunteer_awards", sa.Column("certificate_badge_name", sa.String(255))
    )
    op.add_column(
        "volunteer_awards",
        sa.Column("certificate_retry_at", sa.DateTime(timezone=True)),
    )
    op.create_index(
        "ix_volunteer_award_certificate_due",
        "volunteer_awards",
        ["certificate_retry_at", "id"],
        postgresql_where=sa.text("certificate_retry_at IS NOT NULL"),
    )
    op.create_unique_constraint(
        "uq_volunteer_award_owner", "volunteer_awards", ["id", "volunteer_user_id"]
    )

    op.add_column("event_certificates", sa.Column("badge_award_id", sa.Uuid()))
    for column in ("event_id", "registration_id", "issued_by_user_id"):
        op.alter_column("event_certificates", column, nullable=True)
    op.create_unique_constraint(
        "uq_certificate_badge_award", "event_certificates", ["badge_award_id"]
    )
    op.create_foreign_key(
        "fk_certificate_badge_award_owner",
        "event_certificates",
        "volunteer_awards",
        ["badge_award_id", "volunteer_user_id"],
        ["id", "volunteer_user_id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_certificate_source",
        "event_certificates",
        "(event_id IS NOT NULL AND registration_id IS NOT NULL "
        "AND issued_by_user_id IS NOT NULL AND badge_award_id IS NULL) OR "
        "(event_id IS NULL AND registration_id IS NULL AND badge_award_id IS NOT NULL)",
    )
    # The legacy flag and template pointer never establish an approval.
    # Leave existing certificate rows, snapshots and signatures intact.
    op.drop_column("events", "certificate_release_enabled")

    op.create_table(
        "event_certificate_requests",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "event_id",
            sa.Uuid(),
            sa.ForeignKey("events.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "requested_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("rationale", sa.String(2000), nullable=False),
        sa.Column("requested_recipient_count", sa.Integer(), nullable=False),
        sa.Column("decision", sa.String(12), nullable=False),
        sa.Column(
            "decided_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("rejection_reason", sa.String(2000)),
        sa.Column("generation_status", sa.String(12)),
        sa.Column("issued_at", sa.DateTime(timezone=True)),
        sa.Column(
            "template_version_id",
            sa.Uuid(),
            sa.ForeignKey(
                "event_certificate_template_versions.id", ondelete="RESTRICT"
            ),
        ),
        sa.UniqueConstraint("id", "event_id", name="uq_certificate_request_event"),
        sa.CheckConstraint(
            "(decision = 'PENDING' AND decided_at IS NULL AND decided_by_user_id IS NULL "
            "AND rejection_reason IS NULL AND generation_status IS NULL) OR "
            "(decision = 'REJECTED' AND decided_at IS NOT NULL AND decided_by_user_id IS NOT NULL "
            "AND rejection_reason IS NOT NULL AND generation_status IS NULL) OR "
            "(decision = 'APPROVED' AND decided_at IS NOT NULL AND decided_by_user_id IS NOT NULL "
            "AND rejection_reason IS NULL AND generation_status IS NOT NULL "
            "AND generation_status IN ('ISSUING', 'ISSUED', 'FAILED'))",
            name="ck_certificate_request_decision",
        ),
    )
    op.create_index(
        "uq_certificate_request_open",
        "event_certificate_requests",
        ["event_id"],
        unique=True,
        postgresql_where=sa.text("decision IN ('PENDING', 'APPROVED')"),
    )
    op.create_index(
        "ix_certificate_request_event_history",
        "event_certificate_requests",
        ["event_id", "requested_at", "id"],
    )
    op.create_index(
        "ix_certificate_request_queue",
        "event_certificate_requests",
        ["decision", "requested_at", "id"],
    )
    op.create_index(
        "ix_certificate_request_generation",
        "event_certificate_requests",
        ["generation_status", "decided_at", "id"],
    )
    op.create_table(
        "event_certificate_recipients",
        sa.Column("request_id", sa.Uuid(), primary_key=True),
        sa.Column("registration_id", sa.Uuid(), primary_key=True),
        sa.Column("event_id", sa.Uuid(), nullable=False),
        sa.Column("verified_hours", sa.Numeric(8, 2), nullable=False),
        sa.ForeignKeyConstraint(
            ["request_id", "event_id"],
            ["event_certificate_requests.id", "event_certificate_requests.event_id"],
            name="fk_certificate_recipient_request",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["registration_id", "event_id"],
            ["event_registrations.id", "event_registrations.event_id"],
            name="fk_certificate_recipient_registration",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_certificate_recipient_registration",
        "event_certificate_recipients",
        ["registration_id"],
    )
    op.execute("""
        INSERT INTO permissions (id, code, name, category, module, is_active)
        VALUES (gen_random_uuid(), 'certificates.review_events',
                'Review event certificate requests', 'Events & Reports', 'events', true)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code = 'certificates.review_events'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore a pre-migration backup to retain certificate issuance and review history."
    )
