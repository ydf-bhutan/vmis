"""Remove announcement deletion permission."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261012_0027"
down_revision = "20261011_0026"
branch_labels = depends_on = None


def upgrade():
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN "
            "(SELECT id FROM permissions WHERE code='announcements.delete')"
        )
    )
    op.execute(sa.text("DELETE FROM permissions WHERE code='announcements.delete'"))


def downgrade():
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.String()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    op.execute(
        postgresql.insert(permissions)
        .values(
            id=uuid.uuid4(),
            code="announcements.delete",
            name="Delete announcements",
            description="Delete draft or published announcements.",
            category="Organization & Administration",
            module="announcements",
        )
        .on_conflict_do_nothing(index_elements=["code"])
    )
    op.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id,permission_id) "
            "SELECT r.id,p.id FROM roles r CROSS JOIN permissions p "
            "WHERE r.code='ADMIN' AND p.code='announcements.delete' "
            "ON CONFLICT DO NOTHING"
        )
    )
