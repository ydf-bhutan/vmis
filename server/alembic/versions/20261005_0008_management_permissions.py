"""Add granular user-management and role-permission capabilities.

Revision ID: 20261005_0008
Revises: 20261004_0007
"""

from alembic import op

revision = "20261005_0008"
down_revision = "20261004_0007"
branch_labels = None
depends_on = None


PERMISSIONS = (
    (
        "a4cdd256-26fa-480c-85f4-133c24f14db0",
        "users.activate",
        "Activate users",
        "Activate user accounts.",
    ),
    (
        "cb4f4080-8518-45df-a240-f6549755055f",
        "users.resend_invitation",
        "Resend invitations",
        "Issue replacement invitations to pending users.",
    ),
    (
        "e21b0289-7640-4874-8403-0fb657e3cd71",
        "users.send_recovery_link",
        "Send recovery links",
        "Issue password recovery links to active users.",
    ),
    (
        "6568749d-35d9-45b4-872c-7fc42612c81e",
        "permissions.update",
        "Assign role permissions",
        "Assign or remove system permissions on roles.",
    ),
)


def upgrade() -> None:
    for permission_id, code, name, description in PERMISSIONS:
        op.execute(
            f"""
            INSERT INTO permissions (id, code, name, description, category)
            VALUES ('{permission_id}', '{code}', '{name}', '{description}', 'User Management')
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
          AND permission.code IN (
              'users.activate',
              'users.resend_invitation',
              'users.send_recovery_link',
              'permissions.update'
          )
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM permissions
        WHERE code IN (
            'users.activate',
            'users.resend_invitation',
            'users.send_recovery_link',
            'permissions.update'
        )
        """
    )
