"""Grant dedicated organization deletion to ADMIN and retire archive permission."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261116_0097"
down_revision = "20261116_0096"
branch_labels = depends_on = None


def upgrade() -> None:
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
        sa.column("is_active", sa.Boolean()),
    )
    op.execute(
        postgresql.insert(permissions)
        .values(
            id=uuid.uuid4(),
            code="organizations.delete",
            name="Delete organizations",
            description="Permanently delete unused organizations while preserving referenced records.",
            category="Organizations & coordination",
            module="organizations",
            is_active=True,
        )
        .on_conflict_do_nothing(index_elements=["code"])
    )
    op.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r CROSS JOIN permissions p WHERE r.code = 'ADMIN' AND p.code = 'organizations.delete' ON CONFLICT DO NOTHING"
        )
    )
    op.execute(
        sa.text(
            "UPDATE permissions SET is_active = false WHERE code = 'organizations.archive'"
        )
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup before reversing organization deletion permissions."
    )
