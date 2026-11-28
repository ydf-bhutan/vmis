"""Grant coordinators access to assigned Organizations / Institutions."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261117_0101"
down_revision = "20261117_0100"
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
    for code, name, description in [
        (
            "organizations.read_scoped",
            "View assigned organizations",
            "Read Organizations / Institutions within a live coordinator assignment.",
        ),
        (
            "organizations.update_scoped",
            "Edit assigned organizations",
            "Edit Organizations / Institutions within a live coordinator assignment.",
        ),
    ]:
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=name,
                description=description,
                category="Organizations & coordination",
                module="organizations",
                is_active=True,
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
    op.execute(
        """INSERT INTO role_permissions (role_id, permission_id) SELECT r.id, p.id FROM roles r CROSS JOIN permissions p WHERE r.code IN ('CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR') AND p.code IN ('organizations.read_scoped', 'organizations.update_scoped') ON CONFLICT DO NOTHING"""
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup before reversing coordinator permissions."
    )
