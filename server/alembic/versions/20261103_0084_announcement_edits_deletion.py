"""Track published edits and retain deleted announcements with admin authorization."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261103_0084"
down_revision = "20261102_0083"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("announcements", sa.Column("edited_at", sa.DateTime(timezone=True)))
    op.add_column("announcements", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("announcements", sa.Column("deleted_by_user_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_announcements_deleted_by_user_id_users",
        "announcements",
        "users",
        ["deleted_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.create_check_constraint(
        "ck_announcements_edited_published",
        "announcements",
        "edited_at IS NULL OR published_at IS NOT NULL",
    )
    op.create_index(
        "ix_announcements_live_schedule",
        "announcements",
        ["scheduled_at", "id"],
        postgresql_where=sa.text("deleted_at IS NULL AND status = 'SCHEDULED'"),
    )
    connection = op.get_bind()
    connection.execute(
        sa.text("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (:id, 'announcements.delete', 'Delete announcements',
                'Remove announcements from view while retaining audit records.',
                'Communication', 'announcements', true)
        ON CONFLICT (code) DO UPDATE SET is_active = true, name = EXCLUDED.name,
          description = EXCLUDED.description, category = EXCLUDED.category, module = EXCLUDED.module
    """),
        {"id": uuid.uuid4()},
    )
    connection.execute(
        sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code = 'announcements.delete'
        ON CONFLICT DO NOTHING
    """)
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM announcements WHERE edited_at IS NOT NULL OR deleted_at IS NOT NULL)"
        )
    ):
        raise RuntimeError(
            "Cannot discard retained announcement edit/deletion metadata"
        )
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code = 'announcements.delete')"
    )
    op.execute("DELETE FROM permissions WHERE code = 'announcements.delete'")
    op.drop_index("ix_announcements_live_schedule", table_name="announcements")
    op.drop_constraint(
        "ck_announcements_edited_published", "announcements", type_="check"
    )
    op.drop_constraint(
        "fk_announcements_deleted_by_user_id_users", "announcements", type_="foreignkey"
    )
    op.drop_column("announcements", "deleted_by_user_id")
    op.drop_column("announcements", "deleted_at")
    op.drop_column("announcements", "edited_at")
