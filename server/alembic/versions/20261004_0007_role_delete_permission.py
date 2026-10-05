"""Align RBAC management permissions with the read-only permission catalog.

Revision ID: 20261004_0007
Revises: 20261004_0006
"""

from alembic import op

revision = "20261004_0007"
down_revision = "20261004_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        DELETE FROM permissions
        WHERE code IN (
            'permissions.create',
            'permissions.update',
            'permissions.delete'
        )
        """
    )
    op.execute(
        """
        INSERT INTO permissions (id, code, name, description, category)
        VALUES (
            '6df67e26-95b9-4f22-a737-bcab915ba606',
            'roles.delete',
            'Delete roles',
            'Delete custom roles.',
            'User Management'
        )
        ON CONFLICT (code) DO UPDATE SET
            name = EXCLUDED.name,
            description = EXCLUDED.description,
            category = EXCLUDED.category
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM roles AS role
        CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN'
          AND permission.code = 'roles.delete'
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM permissions WHERE code = 'roles.delete'")
    op.execute(
        """
        INSERT INTO permissions (id, code, name, description, category)
        VALUES (
            'fd32f171-9f1a-4477-a065-9f2321fc86c9',
            'permissions.delete',
            'Delete permissions',
            'Delete permissions.',
            'User Management'
        )
        ON CONFLICT (code) DO NOTHING
        """
    )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM roles AS role
        CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN'
          AND permission.code = 'permissions.delete'
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )
