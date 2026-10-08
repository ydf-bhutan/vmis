"""Event-type and skill master data and their management permissions."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261008_0018"
down_revision = "20261008_0017"
branch_labels = depends_on = None


def upgrade() -> None:
    for table, name_length in (("event_types", 100), ("skills", 150)):
        op.create_table(
            table,
            sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
            sa.Column("name", sa.String(name_length), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column(
                "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
            ),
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
            sa.CheckConstraint("length(btrim(name)) > 0", name=f"ck_{table}_name"),
            sa.CheckConstraint(
                "description IS NULL OR length(description) <= 10000",
                name=f"ck_{table}_description",
            ),
        )
        op.create_index(
            f"uq_{table}_name_lower",
            table,
            [sa.text("lower(btrim(name))")],
            unique=True,
        )

    # UUIDs identify records consistently with the existing resource catalogs.
    # Snapshot permissions here so historical migrations do not depend on seeders.
    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        sa.column("code", sa.String()),
        sa.column("name", sa.String()),
        sa.column("description", sa.Text()),
        sa.column("category", sa.String()),
        sa.column("module", sa.String()),
    )
    for resource, title in (("event_types", "event types"), ("skills", "skills")):
        for action, label, description in (
            ("read", "View", "Read the catalog of"),
            ("create", "Create", "Add new"),
            ("update", "Edit", "Change names and descriptions of"),
            ("deactivate", "Activate or deactivate", "Change availability of"),
            ("delete", "Delete", "Permanently delete unused"),
        ):
            code = f"{resource}.{action}"
            op.execute(
                postgresql.insert(permissions)
                .values(
                    id=uuid.uuid4(),
                    code=code,
                    name=f"{label} {title}",
                    description=f"{description} {title}.",
                    category="Categories & Frameworks",
                    module=resource,
                )
                .on_conflict_do_nothing(index_elements=["code"])
            )
            op.execute(
                sa.text(
                    "INSERT INTO role_permissions (role_id, permission_id) "
                    "SELECT r.id, p.id FROM roles r CROSS JOIN permissions p "
                    f"WHERE r.code = 'ADMIN' AND p.code = '{code}' ON CONFLICT DO NOTHING"
                )
            )


def downgrade() -> None:
    codes = ",".join(
        f"'{resource}.{action}'"
        for resource in ("event_types", "skills")
        for action in ("read", "create", "update", "deactivate", "delete")
    )
    op.execute(
        sa.text(
            "DELETE FROM role_permissions WHERE permission_id IN "
            f"(SELECT id FROM permissions WHERE code IN ({codes}))"
        )
    )
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("skills")
    op.drop_table("event_types")
