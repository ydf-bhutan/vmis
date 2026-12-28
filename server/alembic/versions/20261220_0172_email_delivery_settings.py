"""Add managed email settings, sender cooldowns and reserved quota accounting."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261220_0172"
down_revision = "20261218_0171"
branch_labels = depends_on = None


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_notification_receipts_email_job ON notification_receipts (email_job_id) WHERE email_job_id IS NOT NULL"
        )
        op.execute(
            "CREATE INDEX CONCURRENTLY IF NOT EXISTS ix_workflow_verification_dispatch ON workflow_events (created_at, id) WHERE processed_at IS NULL AND topic = 'email.VERIFICATION_REQUESTED'"
        )
    op.create_table(
        "email_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("options", postgresql.JSONB(), nullable=False),
        sa.Column("smtp_password", sa.LargeBinary(), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "id = 1 AND version > 0", name="ck_email_settings_singleton"
        ),
    )
    op.create_table(
        "email_sender_pauses",
        sa.Column("sender_scope", sa.String(64), primary_key=True),
        sa.Column("retry_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("probe_id", sa.Uuid(), nullable=True),
        sa.Column("reason", sa.String(50), nullable=False),
    )
    op.add_column(
        "email_send_reservations",
        sa.Column("critical", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (gen_random_uuid(), 'email_delivery.manage', 'Manage email delivery settings',
                'Manage email sender configuration and quotas', 'Settings & Catalogs', 'email_delivery', true)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code = 'email_delivery.manage'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            "DROP INDEX CONCURRENTLY IF EXISTS ix_workflow_verification_dispatch"
        )
        op.execute(
            "DROP INDEX CONCURRENTLY IF EXISTS ix_notification_receipts_email_job"
        )
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code = 'email_delivery.manage')"
    )
    op.execute("DELETE FROM permissions WHERE code = 'email_delivery.manage'")
    op.drop_column("email_send_reservations", "critical")
    op.drop_table("email_sender_pauses")
    op.drop_table("email_settings")
