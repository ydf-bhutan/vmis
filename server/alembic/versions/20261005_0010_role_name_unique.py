"""Enforce case-insensitive role-name uniqueness.

Revision ID: 20261005_0010
Revises: 20261005_0009
"""

import sqlalchemy as sa

from alembic import op

revision = "20261005_0010"
down_revision = "20261005_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Older VMIS versions validated role names only in application code, so two
    # concurrent requests or manually inserted data could leave duplicate names.
    # Preserve every role and all of its assignments. Keep the preferred
    # (system/oldest) role's display name and give later duplicates a stable,
    # unique suffix derived from their already-unique code and UUID.
    op.execute(
        """
        WITH ranked_roles AS (
            SELECT
                id,
                row_number() OVER (
                    PARTITION BY lower(name)
                    ORDER BY is_system_role DESC, created_at ASC, id ASC
                ) AS duplicate_number
            FROM roles
        )
        UPDATE roles AS role
        SET name =
            left(role.name, 80)
            || ' ['
            || left(role.code, 25)
            || ':'
            || role.id::text
            || ']'
        FROM ranked_roles
        WHERE role.id = ranked_roles.id
          AND ranked_roles.duplicate_number > 1
        """
    )
    op.create_index(
        "uq_roles_name_lower", "roles", [sa.text("lower(name)")], unique=True
    )


def downgrade() -> None:
    op.drop_index("uq_roles_name_lower", table_name="roles")
