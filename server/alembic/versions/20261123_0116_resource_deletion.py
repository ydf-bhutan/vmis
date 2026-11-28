"""Record deleted resources while retaining their attachments and audit history."""

import sqlalchemy as sa

from alembic import op

revision = "20261123_0116"
down_revision = "20261122_0115"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("resources", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("resources", sa.Column("deleted_by_user_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_resources_deleted_by_user_id_users",
        "resources",
        "users",
        ["deleted_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.execute("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (gen_random_uuid(), 'resources.delete', 'Delete resources',
                'Remove library resources from view.', 'Communication', 'resources', true)
        ON CONFLICT (code) DO UPDATE SET is_active = true
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND r.is_system_role AND p.code = 'resources.delete'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(
            sa.text(
                "SELECT EXISTS (SELECT 1 FROM resources WHERE deleted_at IS NOT NULL)"
            )
        )
        .scalar()
    ):
        raise RuntimeError("Cannot downgrade while deleted resources exist")
    op.execute("DELETE FROM permissions WHERE code = 'resources.delete'")
    op.drop_constraint(
        "fk_resources_deleted_by_user_id_users", "resources", type_="foreignkey"
    )
    op.drop_column("resources", "deleted_by_user_id")
    op.drop_column("resources", "deleted_at")
