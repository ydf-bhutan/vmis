"""Add audit-log read permission.

Revision ID: 20261007_0012
Revises: 17403c45120b
"""

from alembic import op

revision = "20261007_0012"
down_revision = "17403c45120b"
branch_labels = None
depends_on = None

PERMISSION_ID = "3d21b7e8-2d17-4fc7-96bb-66b1cf0ad49a"
PERMISSION_CODE = "audit_logs.read"


def upgrade() -> None:
    op.execute(
        f"""
        INSERT INTO permissions (id, code, name, description, category)
        VALUES (
            '{PERMISSION_ID}',
            '{PERMISSION_CODE}',
            'Read audit logs',
            'View and export system audit logs.',
            'Organization & Administration'
        )
        ON CONFLICT (code) DO UPDATE SET
            name = EXCLUDED.name,
            description = EXCLUDED.description,
            category = EXCLUDED.category
        """
    )
    op.execute(
        f"""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM roles AS role CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN' AND permission.code = '{PERMISSION_CODE}'
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        DELETE FROM role_permissions
        WHERE permission_id IN (
            SELECT id FROM permissions WHERE code = '{PERMISSION_CODE}'
        )
        """
    )
    op.execute(f"DELETE FROM permissions WHERE code = '{PERMISSION_CODE}'")
