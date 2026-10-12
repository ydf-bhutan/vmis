"""Audience-aware announcements and private attachments."""

import uuid

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261011_0024"
down_revision = "20261009_0023"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "announcements",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False, server_default=""),
        sa.Column("content", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="DRAFT"),
        sa.Column("publish_method", sa.String(20)),
        sa.Column("target_all", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("scheduled_at", sa.DateTime(timezone=True)),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("archived_at", sa.DateTime(timezone=True)),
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
            "status IN ('DRAFT','SCHEDULED','PUBLISHED','ARCHIVED')",
            name="ck_announcements_status",
        ),
        sa.CheckConstraint(
            "publish_method IS NULL OR publish_method IN ('NOW','SCHEDULED')",
            name="ck_announcements_publish_method",
        ),
        sa.CheckConstraint("length(title) <= 200", name="ck_announcements_title"),
        sa.CheckConstraint(
            "(status <> 'SCHEDULED' OR scheduled_at IS NOT NULL) AND (status <> 'PUBLISHED' OR published_at IS NOT NULL) AND (status <> 'ARCHIVED' OR archived_at IS NOT NULL)",
            name="ck_announcements_status_dates",
        ),
    )
    op.create_index(
        "ix_announcements_created_by_user_id", "announcements", ["created_by_user_id"]
    )
    op.create_index(
        "ix_announcements_status_publish", "announcements", ["status", "published_at"]
    )
    op.create_index(
        "ix_announcements_status_schedule", "announcements", ["status", "scheduled_at"]
    )
    op.create_index("ix_announcements_created", "announcements", ["created_at"])
    for table, target, target_table in (
        ("announcement_roles", "role_id", "roles"),
        ("announcement_locations", "location_id", "locations"),
        ("announcement_organizations", "organization_id", "organizations"),
    ):
        op.create_table(
            table,
            sa.Column(
                "announcement_id",
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey("announcements.id", ondelete="CASCADE"),
                primary_key=True,
            ),
            sa.Column(
                target,
                postgresql.UUID(as_uuid=True),
                sa.ForeignKey(f"{target_table}.id", ondelete="RESTRICT"),
                primary_key=True,
            ),
        )
    op.create_table(
        "announcement_attachments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "announcement_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("announcements.id", ondelete="CASCADE"),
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
        sa.CheckConstraint("file_size > 0", name="ck_announcement_attachments_size"),
        sa.UniqueConstraint(
            "announcement_id", "file_id", name="uq_announcement_attachment"
        ),
    )
    op.create_index(
        "ix_announcement_attachments_announcement_id",
        "announcement_attachments",
        ["announcement_id"],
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
        "read": "View all announcements",
        "create": "Create announcements",
        "update": "Edit announcements",
        "publish": "Publish announcements",
        "archive": "Archive announcements",
    }
    for action, label in labels.items():
        code = f"announcements.{action}"
        op.execute(
            postgresql.insert(permissions)
            .values(
                id=uuid.uuid4(),
                code=code,
                name=label,
                description=f"{label}.",
                category="Organization & Administration",
                module="announcements",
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
        f"'announcements.{action}'"
        for action in ("read", "create", "update", "publish", "archive")
    )
    op.execute(
        sa.text(
            f"DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code IN ({codes}))"
        )
    )
    op.execute(sa.text(f"DELETE FROM permissions WHERE code IN ({codes})"))
    op.drop_table("announcement_attachments")
    op.drop_table("announcement_organizations")
    op.drop_table("announcement_locations")
    op.drop_table("announcement_roles")
    op.drop_table("announcements")
