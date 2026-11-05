"""Retain owner-deleted testimonials for administrator history."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261106_0086"
down_revision = "20261106_0085"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column("testimonials", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("testimonials", sa.Column("deleted_by_user_id", sa.Uuid()))
    op.create_foreign_key(
        "fk_testimonials_deleted_by_user_id_users",
        "testimonials",
        "users",
        ["deleted_by_user_id"],
        ["id"],
        ondelete="SET NULL",
    )
    connection = op.get_bind()
    connection.execute(
        sa.text("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (:id, 'testimonials.delete_own', 'Delete own testimonials',
                'Remove your own testimonial from your list and public display while retaining administrator history.',
                'Organization & Administration', 'testimonials', true)
        ON CONFLICT (code) DO NOTHING
        """),
        {"id": uuid.uuid4()},
    )
    connection.execute(
        sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code IN ('ADMIN', 'VOLUNTEER', 'CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR')
          AND p.code = 'testimonials.delete_own'
        ON CONFLICT DO NOTHING
        """)
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM testimonials WHERE deleted_at IS NOT NULL)"
        )
    ):
        raise RuntimeError("Cannot discard retained testimonial deletion metadata")
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id IN "
        "(SELECT id FROM permissions WHERE code = 'testimonials.delete_own')"
    )
    op.execute("DELETE FROM permissions WHERE code = 'testimonials.delete_own'")
    op.drop_constraint(
        "fk_testimonials_deleted_by_user_id_users", "testimonials", type_="foreignkey"
    )
    op.drop_column("testimonials", "deleted_by_user_id")
    op.drop_column("testimonials", "deleted_at")
