"""Grant read access to Cluster Coordinators within assigned Dzongkhags."""

from alembic import op

revision = "20261201_0139"
down_revision = "20261201_0138"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (
            gen_random_uuid(),
            'coordinators.assignments_view_scoped',
            'View Cluster Coordinators in assigned Dzongkhags',
            'Read current Cluster Coordinator appointments within assigned Dzongkhags.',
            'People & Organizations',
            'coordinators',
            true
        )
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id
        FROM roles r CROSS JOIN permissions p
        WHERE r.code IN ('ADMIN', 'DZONGKHAG_COORDINATOR')
          AND p.code = 'coordinators.assignments_view_scoped'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions WHERE permission_id IN (
            SELECT id FROM permissions WHERE code = 'coordinators.assignments_view_scoped'
        )
    """)
    op.execute(
        "DELETE FROM permissions WHERE code = 'coordinators.assignments_view_scoped'"
    )
