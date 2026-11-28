"""Managed resource library with role-scoped private attachments."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261011_0025"
down_revision = "20261011_0024"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "resources",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "resource_category_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("resource_categories.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("resource_date", sa.Date(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("archived_from_status", sa.String(20)),
        sa.Column("access_all", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_by_user_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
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
        sa.CheckConstraint(
            "status IN ('DRAFT','ACTIVE','ARCHIVED')", name="ck_resources_status"
        ),
        sa.CheckConstraint(
            "archived_from_status IS NULL OR archived_from_status IN ('DRAFT','ACTIVE')",
            name="ck_resources_archived_from_status",
        ),
        sa.CheckConstraint(
            "(status = 'ARCHIVED' AND archived_at IS NOT NULL AND archived_from_status IS NOT NULL) OR "
            "(status <> 'ARCHIVED' AND archived_at IS NULL AND archived_from_status IS NULL)",
            name="ck_resources_archive_state",
        ),
    )
    op.create_index(
        "ix_resources_resource_category_id", "resources", ["resource_category_id"]
    )
    op.create_index(
        "ix_resources_created_by_user_id", "resources", ["created_by_user_id"]
    )
    op.create_index(
        "ix_resources_status_date", "resources", ["status", "resource_date"]
    )
    op.create_index("ix_resources_created_at", "resources", ["created_at"])

    op.create_table(
        "resource_roles",
        sa.Column(
            "resource_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("resources.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "role_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("roles.id", ondelete="RESTRICT"),
            primary_key=True,
        ),
    )
    op.create_table(
        "resource_attachments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "resource_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("resources.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "file_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("files.id", ondelete="RESTRICT"),
            nullable=False,
            unique=True,
        ),
        sa.Column("file_name", sa.String(500), nullable=False),
        sa.Column("file_size", sa.BigInteger(), nullable=False),
        sa.Column("mime_type", sa.String(150), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("file_size > 0", name="ck_resource_attachments_size"),
        sa.UniqueConstraint("resource_id", "file_id", name="uq_resource_attachment"),
    )
    op.create_index(
        "ix_resource_attachments_resource_id",
        "resource_attachments",
        ["resource_id"],
    )

    permissions = sa.table(
        "permissions",
        sa.column("id", postgresql.UUID(as_uuid=True)),
        *[
            sa.column(key, sa.String())
            for key in ("code", "name", "description", "category", "module")
        ],
    )
    labels = {
        "read": "View all resources",
        "create": "Create resources",
        "update": "Edit resources",
        "archive": "Archive resources",
    }
    for action, label in labels.items():
        code = f"resources.{action}"
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=label,
                description=f"{label}.",
                category="Organization & Administration",
                module="resources",
            )
            .on_conflict_do_nothing(index_elements=["code"])
        )
        op.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p "
                f"WHERE r.code='ADMIN' AND p.code='{code}' ON CONFLICT DO NOTHING"
            )
        )


def downgrade():
    codes = ",".join(
        f"'resources.{action}'" for action in ("read", "create", "update", "archive")
    )
    op.execute(
        sa.text(
            f"DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code IN ({codes}))"
        )
    )
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("resource_attachments")
    op.drop_table("resource_roles")
    op.drop_table("resources")
