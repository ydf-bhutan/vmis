"""Authorize users to delete their own feedback."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261105_0089_feedback"
down_revision = "20261104_0088_feedback"
branch_labels = depends_on = None


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("""
            INSERT INTO permissions
                (id, code, name, description, category, module, is_active)
            VALUES
                (:id, 'feedback.delete_own', 'Delete own overall feedback',
                 'Delete feedback submissions created by the signed-in user.',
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
            WHERE r.code IN (
                'ADMIN', 'APPLICANT', 'VOLUNTEER', 'COORDINATOR',
                'CLUSTER_COORDINATOR', 'DZONGKHAG_COORDINATOR'
            )
              AND p.code = 'feedback.delete_own'
            ON CONFLICT DO NOTHING
        """)
    )


def downgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text("""
            DELETE FROM role_permissions
            WHERE permission_id = (
                SELECT id FROM permissions WHERE code = 'feedback.delete_own'
            )
        """)
    )
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code = 'feedback.delete_own'")
    )
