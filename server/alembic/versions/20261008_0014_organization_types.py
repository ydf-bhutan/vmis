"""Add organization-type management and admin permissions.

Revision ID: 20261008_0014
Revises: 20261008_0013
"""

from uuid import NAMESPACE_URL, uuid5

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261008_0014"
down_revision = "20261008_0013"
branch_labels = None
depends_on = None

SEED_TYPES = (
    ("School", "Primary and secondary educational institutions."),
    ("College", "Tertiary institutions offering diploma and degree programmes."),
    ("University", "Higher education and research institutions."),
    ("Training Institute", "Vocational and professional training institutions."),
    ("Government Agency", "Public-sector ministries, departments and agencies."),
    ("NGO / CSO", "Non-profit and civil society organizations."),
)

PERMISSIONS = (
    ("read", "Read organization types", "View organization and institution types."),
    (
        "create",
        "Create organization types",
        "Create organization and institution types.",
    ),
    ("update", "Update organization types", "Edit organization and institution types."),
    (
        "delete",
        "Delete organization types",
        "Delete unused organization and institution types.",
    ),
    (
        "deactivate",
        "Activate or deactivate organization types",
        "Change organization-type availability.",
    ),
)


def upgrade() -> None:
    table = op.create_table(
        "organization_types",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("number", sa.Integer(), sa.Identity(start=7), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("number >= 1", name="ck_organization_types_number_positive"),
    )
    op.create_index(
        "uq_organization_types_number", "organization_types", ["number"], unique=True
    )
    op.create_index(
        "uq_organization_types_name_lower",
        "organization_types",
        [sa.text("lower(name)")],
        unique=True,
    )
    op.bulk_insert(
        table,
        [
            {
                "id": uuid5(NAMESPACE_URL, f"vmis:organization-types:{name}"),
                "number": number,
                "name": name,
                "description": description,
            }
            for number, (name, description) in enumerate(SEED_TYPES, start=1)
        ],
    )

    permission_table = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String(150)),
        sa.column("name", sa.String(150)),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String(100)),
    )
    for action, name, description in PERMISSIONS:
        code = f"organization_types.{action}"
        statement = postgresql.insert(permission_table).values(
            id=uuid5(NAMESPACE_URL, f"vmis:permissions:{code}"),
            code=code,
            name=name,
            description=description,
            category="Categories & Frameworks",
        )
        op.execute(
            statement.on_conflict_do_update(
                index_elements=[permission_table.c.code],
                set_={
                    "name": statement.excluded.name,
                    "description": statement.excluded.description,
                    "category": statement.excluded.category,
                },
            )
        )
    op.execute(
        """
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT role.id, permission.id
        FROM roles AS role CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN' AND permission.code IN (
            'organization_types.read', 'organization_types.create',
            'organization_types.update', 'organization_types.delete',
            'organization_types.deactivate'
        )
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        """
        DELETE FROM role_permissions WHERE permission_id IN (
            SELECT id FROM permissions WHERE code IN (
                'organization_types.read', 'organization_types.create',
                'organization_types.update', 'organization_types.delete',
                'organization_types.deactivate'
            )
        )
        """
    )
    op.execute(
        """
        DELETE FROM permissions WHERE code IN (
            'organization_types.read', 'organization_types.create',
            'organization_types.update', 'organization_types.delete',
            'organization_types.deactivate'
        )
        """
    )
    op.drop_index("uq_organization_types_name_lower", table_name="organization_types")
    op.drop_index("uq_organization_types_number", table_name="organization_types")
    op.drop_table("organization_types")
