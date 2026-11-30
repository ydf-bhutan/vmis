"""Ensure built-in reporting roles can access Reports."""

import sqlalchemy as sa

from alembic import op

revision = "20261130_0135"
down_revision = "20261130_0134"
branch_labels = depends_on = None


def upgrade() -> None:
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
              AND permission.code = 'reports.read'
              AND permission.is_active
            ON CONFLICT DO NOTHING
        """)
    )


def downgrade() -> None:
    # This reconciles required built-in grants and intentionally does not remove
    # access that may predate this revision or have been explicitly assigned.
    pass
