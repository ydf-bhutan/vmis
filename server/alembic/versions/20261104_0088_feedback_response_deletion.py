"""Authorize administrator deletion of feedback responses."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261104_0088_feedback"
down_revision = "20261104_0087_feedback"
branch_labels = depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("""
            INSERT INTO permissions
                (id, code, name, description, category, module, is_active)
            VALUES
                (:id, 'feedback.delete', 'Delete overall feedback',
                 'Delete feedback submissions and their answers.',
                 'Communication', 'feedback', true)
            ON CONFLICT (code) DO UPDATE SET
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                category = EXCLUDED.category,
                module = EXCLUDED.module,
                is_active = true
        """),
        {"id": uuid.uuid4()},
    )
    connection.execute(
        sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, p.id
            FROM roles r CROSS JOIN permissions p
            WHERE r.code = 'ADMIN' AND p.code = 'feedback.delete'
            ON CONFLICT DO NOTHING
        """)
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("""
            DELETE FROM role_permissions
            WHERE permission_id = (
                SELECT id FROM permissions WHERE code = 'feedback.delete'
            )
        """)
    )
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code = 'feedback.delete'")
    )
