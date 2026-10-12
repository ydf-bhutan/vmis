"""Retained account deletion with audit metadata and dedicated permission."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "20261007_0014"
down_revision = "20261007_0013"
branch_labels = depends_on = None


def upgrade():
    op.add_column("users", sa.Column("deleted_at", sa.DateTime(timezone=True)))
    op.add_column("users", sa.Column("deleted_by_user_id", sa.Uuid()))
    op.add_column("users", sa.Column("deletion_reason", sa.Text()))
    op.create_index("ix_users_deleted_at", "users", ["deleted_at"])
    op.create_foreign_key(
        "fk_users_deleted_by",
        "users",
        "users",
        ["deleted_by_user_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "ck_users_deleted_status",
        "users",
        "deleted_at IS NULL OR status = 'DEACTIVATED'",
    )
    op.create_check_constraint(
        "ck_users_deletion_metadata",
        "users",
        "(deleted_at IS NULL AND deleted_by_user_id IS NULL AND deletion_reason IS NULL) OR (deleted_at IS NOT NULL AND deleted_by_user_id IS NOT NULL AND deletion_reason IS NOT NULL AND length(btrim(deletion_reason)) BETWEEN 3 AND 1000)",
    )
    db = op.get_bind()
    db.execute(
        sa.text(
            "INSERT INTO permissions (id,code,name,description,category,module) VALUES (:id,'users.delete','Delete users','Delete accounts while retaining historical records','User Management','users') ON CONFLICT (code) DO UPDATE SET is_active=true"
        ),
        {"id": uuid4()},
    )
    db.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code='users.delete' ON CONFLICT DO NOTHING"
        )
    )


def downgrade():
    if op.get_bind().scalar(
        sa.text("SELECT EXISTS(SELECT 1 FROM users WHERE deleted_at IS NOT NULL)")
    ):
        raise RuntimeError(
            "Cannot downgrade while deleted accounts exist: preserve deletion metadata and account protections"
        )
    op.drop_constraint("ck_users_deletion_metadata", "users", type_="check")
    op.drop_constraint("ck_users_deleted_status", "users", type_="check")
    op.drop_constraint("fk_users_deleted_by", "users", type_="foreignkey")
    op.drop_index("ix_users_deleted_at", table_name="users")
    for column in ("deletion_reason", "deleted_by_user_id", "deleted_at"):
        op.drop_column("users", column)
    op.get_bind().execute(
        sa.text("UPDATE permissions SET is_active=false WHERE code='users.delete'")
    )
