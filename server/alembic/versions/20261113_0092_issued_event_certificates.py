"""Persist immutable event certificate snapshots, signatures and revocations."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261113_0092_event"
down_revision = "20261113_0091_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_certificates",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "event_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("events.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "registration_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("event_registrations.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "volunteer_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "template_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey(
                "event_certificate_template_versions.id", ondelete="RESTRICT"
            ),
            nullable=False,
        ),
        sa.Column("snapshot", postgresql.JSONB(), nullable=False),
        sa.Column("cid_hash", sa.String(64), nullable=False),
        sa.Column("signature", sa.Text(), nullable=False),
        sa.Column("signature_algorithm", sa.String(30), nullable=False),
        sa.Column("public_key_pem", sa.Text(), nullable=False),
        sa.Column("key_id", sa.String(64), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="ISSUED"),
        sa.Column(
            "issued_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "issued_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "revoked_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True)),
        sa.Column("revocation_reason", sa.String(2000)),
        sa.UniqueConstraint(
            "registration_id", name="uq_event_certificate_registration"
        ),
        sa.CheckConstraint(
            "status IN ('ISSUED', 'REVOKED')", name="ck_event_certificate_status"
        ),
        sa.CheckConstraint(
            "(status = 'ISSUED' AND revoked_at IS NULL) OR (status = 'REVOKED' AND revoked_at IS NOT NULL)",
            name="ck_event_certificate_revocation_state",
        ),
    )
    op.create_index(
        "ix_event_certificate_volunteer",
        "event_certificates",
        ["volunteer_user_id", "issued_at"],
    )


def downgrade() -> None:
    if op.get_bind().scalar(sa.text("SELECT EXISTS (SELECT 1 FROM event_certificates)")):
        raise RuntimeError("Cannot discard issued certificate history")
    op.drop_index("ix_event_certificate_volunteer", table_name="event_certificates")
    op.drop_table("event_certificates")
