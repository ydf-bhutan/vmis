"""Add the event coordinator management permission."""

from alembic import op

revision = "20261125_0121"
down_revision = "20261125_0120"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (gen_random_uuid(), 'events.coordinators', 'Manage event coordinators',
                'Manage event coordinators', 'Events & Reports', 'events', true)
        ON CONFLICT (code) DO UPDATE SET is_active = true
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code IN ('ADMIN', 'DZONGKHAG_COORDINATOR')
          AND r.is_system_role AND p.code = 'events.coordinators'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("DELETE FROM permissions WHERE code = 'events.coordinators'")
