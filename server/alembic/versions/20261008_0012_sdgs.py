"""Add SDG catalog.

Revision ID: 20261008_0012
Revises: 20261008_0011a
"""

from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op
from app.db.migration_compat import has_canonical_table

revision = "20261008_0012"
down_revision = "20261008_0011a"
branch_labels = None
depends_on = None


PERMISSIONS = (
    (
        "5206d6ae-c75e-4b03-bb20-6c82c2410551",
        "sdgs.read",
        "Read SDGs",
        "View Sustainable Development Goals.",
    ),
    (
        "049945b5-cc30-4cf9-9d68-1a293da2c23b",
        "sdgs.create",
        "Create SDGs",
        "Create Sustainable Development Goals.",
    ),
    (
        "bcbadf91-0d0c-440d-9a69-ba751f9379a2",
        "sdgs.update",
        "Update SDGs",
        "Edit Sustainable Development Goals.",
    ),
    (
        "68686579-10b0-4236-9796-905b4c538e53",
        "sdgs.delete",
        "Delete SDGs",
        "Delete unused Sustainable Development Goals.",
    ),
    (
        "30b7e090-95f3-4425-87fe-033c72830f1f",
        "sdgs.deactivate",
        "Activate or deactivate SDGs",
        "Change Sustainable Development Goal availability.",
    ),
)

SDGS = (
    (
        "f75666dd-e50d-49f2-9729-6bd11c12b203",
        1,
        "No Poverty",
        "End poverty in all its forms everywhere.",
    ),
    (
        "d981cc29-faf1-4451-8dab-e835ce323b39",
        2,
        "Zero Hunger",
        (
            "End hunger, achieve food security and improved nutrition, and promote "
            "sustainable agriculture."
        ),
    ),
    (
        "0cbd1f78-5b5f-467f-976e-477efbde53f7",
        3,
        "Good Health and Well-being",
        "Ensure healthy lives and promote well-being for all at all ages.",
    ),
    (
        "59a5d4de-a84d-4f48-b298-ab9d122816a3",
        4,
        "Quality Education",
        (
            "Ensure inclusive and equitable quality education and promote lifelong "
            "learning opportunities for all."
        ),
    ),
    (
        "0dcb6288-5848-4dec-8ffd-c3b4c2b7a073",
        5,
        "Gender Equality",
        "Achieve gender equality and empower all women and girls.",
    ),
    (
        "b7acf767-260c-40e4-aa96-5e6017d69fea",
        6,
        "Clean Water and Sanitation",
        (
            "Ensure availability and sustainable management of water and sanitation "
            "for all."
        ),
    ),
)


def upgrade() -> None:
    if has_canonical_table(op.get_bind(), "sdgs", "goal_number"):
        return
    op.create_table(
        "sdgs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(150), nullable=False),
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
        sa.CheckConstraint("number >= 1", name="ck_sdgs_number_positive"),
    )
    op.create_index("uq_sdgs_number", "sdgs", ["number"], unique=True)
    op.create_index("uq_sdgs_name_lower", "sdgs", [sa.text("lower(name)")], unique=True)
    for sdg_id, number, name, description in SDGS:
        op.execute(
            sa.text(
                """
                INSERT INTO sdgs (id, number, name, description)
                VALUES (:id, :number, :name, :description)
                ON CONFLICT DO NOTHING
                """
            ).bindparams(
                sa.bindparam(
                    "id", value=UUID(sdg_id), type_=postgresql.UUID(as_uuid=True)
                ),
                number=number,
                name=name,
                description=description,
            )
        )

    for permission_id, code, name, description in PERMISSIONS:
        op.execute(
            f"""
            INSERT INTO permissions (id, code, name, description, category)
            VALUES (
                '{permission_id}',
                '{code}',
                '{name}',
                '{description}',
                'Categories & Frameworks'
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
        FROM roles AS role CROSS JOIN permissions AS permission
        WHERE role.code = 'ADMIN' AND permission.code IN (
            'sdgs.read',
            'sdgs.create',
            'sdgs.update',
            'sdgs.delete',
            'sdgs.deactivate'
        )
        ON CONFLICT (role_id, permission_id) DO NOTHING
        """
    )


def downgrade() -> None:
    if has_canonical_table(op.get_bind(), "sdgs", "goal_number"):
        return
    op.execute(
        "DELETE FROM permissions WHERE code IN "
        "('sdgs.read', 'sdgs.create', 'sdgs.update', 'sdgs.delete', 'sdgs.deactivate')"
    )
    op.drop_index("uq_sdgs_name_lower", table_name="sdgs")
    op.drop_index("uq_sdgs_number", table_name="sdgs")
    op.drop_table("sdgs")
