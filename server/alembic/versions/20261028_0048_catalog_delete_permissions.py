"""Grant dedicated deletion permissions for qualifications and organization types."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261028_0048"
down_revision = "20261028_0047"
branch_labels = depends_on = None

PERMISSIONS = (
    (
        "qualifications.delete",
        "Delete qualifications",
        "Permanently delete unused qualification choices.",
        "qualifications",
    ),
    (
        "organizations.types.delete",
        "Delete organization types",
        "Permanently delete unused organization types while preserving referenced records.",
        "organizations",
    ),
)


def upgrade() -> None:
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    for code, name, description, module in PERMISSIONS:
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=name,
                description=description,
                category="Categories & Frameworks",
                module=module,
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r CROSS JOIN permissions p WHERE r.code = 'ADMIN' AND p.code = :code ON CONFLICT DO NOTHING"
            ).bindparams(code=code)
        )


def downgrade() -> None:
    # Remove only permissions introduced by this revision, never catalog records.
    codes = [row[0] for row in PERMISSIONS]
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code IN :codes)"
        ).bindparams(sa.bindparam("codes", value=codes, expanding=True))
    )
    op.execute(
        sa.text("DELETE FROM permissions WHERE code IN :codes").bindparams(
            sa.bindparam("codes", value=codes, expanding=True)
        )
    )
