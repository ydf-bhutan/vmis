"""Add delete permissions for resource catalogs.

Revision ID: 20261005_0011
Revises: 20261005_0010
"""

from alembic import op

revision = "20261005_0011"
down_revision = "20261005_0010"
branch_labels = None
depends_on = None

PERMISSIONS = (
    (
        "f339295f-a345-4a5b-ae90-bf5f94698d97",
        "volunteer_terms.delete",
        "Delete volunteer terms",
        "Delete unused volunteer terms.",
    ),
    (
        "7b932b19-41ae-4ea5-9301-c6ac05e631bd",
        "resource_categories.delete",
        "Delete resource categories",
        "Delete unused resource categories.",
    ),
)


def upgrade() -> None:
    for permission_id, code, name, description in PERMISSIONS:
        op.execute(
            f"""
            INSERT INTO permissions (id, code, name, description, category)
            VALUES ('{permission_id}', '{code}', '{name}', '{description}', 'Categories & Frameworks')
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
        FROM roles AS role CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN' AND permission.code IN (
            'volunteer_terms.delete', 'resource_categories.delete'
        )
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        "DELETE FROM permissions WHERE code IN "
        "('volunteer_terms.delete', 'resource_categories.delete')"
    )
