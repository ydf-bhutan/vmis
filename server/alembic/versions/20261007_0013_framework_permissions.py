"""Add focus-area and GNH-pillar permissions.

Revision ID: 20261007_0013
Revises: 20261007_0012
"""

from alembic import op

revision = "20261007_0013"
down_revision = "20261007_0012"
branch_labels = None
depends_on = None

CATEGORY = "Categories & Frameworks"
PERMISSIONS = (
    (
        "69319f82-61e7-4466-a122-95a20c03829a",
        "focus_areas.read",
        "Read focus areas",
        "View available focus areas.",
    ),
    (
        "8e962f8f-c22a-4f1a-ad6a-a621fe977d20",
        "focus_areas.create",
        "Create focus areas",
        "Create new focus areas.",
    ),
    (
        "289fddc8-ded4-48c8-92c1-6e15d7b17048",
        "focus_areas.update",
        "Update focus areas",
        "Update existing focus areas.",
    ),
    (
        "ac777d74-fc3b-4e7f-bbca-97c2d5abe85d",
        "focus_areas.delete",
        "Delete focus areas",
        "Delete existing focus areas.",
    ),
    (
        "43e8b9d7-672b-4fe8-bc59-33dca44848d4",
        "gnh_pillars.read",
        "Read GNH pillars",
        "View available GNH pillars.",
    ),
    (
        "767288e9-5d58-45c6-b413-6e42cc8d245e",
        "gnh_pillars.create",
        "Create GNH pillars",
        "Create new GNH pillars.",
    ),
    (
        "148263d5-c417-48ff-b127-e08d7fa98fb2",
        "gnh_pillars.update",
        "Update GNH pillars",
        "Update existing GNH pillars.",
    ),
    (
        "94e9100a-7b7f-4823-929a-7a6ec4dbeb05",
        "gnh_pillars.delete",
        "Delete GNH pillars",
        "Delete existing GNH pillars.",
    ),
)


def upgrade() -> None:
    for permission_id, code, name, description in PERMISSIONS:
        op.execute(
            f"""
            INSERT INTO permissions (id, code, name, description, category)
            VALUES (
                '{permission_id}', '{code}', '{name}', '{description}', '{CATEGORY}'
            )
            ON CONFLICT (code) DO UPDATE SET
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                category = EXCLUDED.category
            """
        )

    permission_codes = ", ".join(f"'{code}'" for _, code, _, _ in PERMISSIONS)
    op.execute(
        f"""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM roles AS role CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN' AND permission.code IN ({permission_codes})
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    permission_codes = ", ".join(f"'{code}'" for _, code, _, _ in PERMISSIONS)
    op.execute(
        f"""
        DELETE FROM role_permissions
        WHERE permission_id IN (
            SELECT id FROM permissions WHERE code IN ({permission_codes})
        )
        """
    )
    op.execute(f"DELETE FROM permissions WHERE code IN ({permission_codes})")
