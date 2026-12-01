"""Grant the existing report permission group to built-in reporting roles."""

import sqlalchemy as sa

from alembic import op

revision = "20261201_0140"
down_revision = "20261201_0139"
branch_labels = depends_on = None


def upgrade() -> None:
    # RBAC stores task-level permission groups on roles. The auth repository
    # expands those groups to operation codes such as reports.read at runtime.
    op.execute(
        sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT role.id, permission.id
            FROM roles role
            CROSS JOIN permissions permission
            WHERE role.code IN (
                'ADMIN',
                'CLUSTER_COORDINATOR',
                'DZONGKHAG_COORDINATOR'
            )
              AND role.is_active
              AND permission.code = 'reports.view'
              AND permission.is_active
            ON CONFLICT DO NOTHING
        """)
    )


def downgrade() -> None:
    # Reconciliation is additive and does not remove pre-existing grants.
    pass
