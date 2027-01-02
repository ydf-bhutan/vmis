"""Give a person's own skills and achievements a permission of their own.

Until now they came with "Use personal features". Every role that has it keeps them,
except Administrator, whose entries stay stored and return if the permission is given.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261231_0180"
down_revision = "20261231_0179"
branch_labels = depends_on = None

CODE = "portfolio.add_own"


def upgrade() -> None:
    connection = op.get_bind()
    # Role edits wait until every role has been checked, so none are missed.
    op.execute("LOCK TABLE roles, permissions, role_permissions IN EXCLUSIVE MODE")
    connection.execute(
        sa.text("""
            INSERT INTO permissions (id, code, name, description, category, module, is_active)
            VALUES (gen_random_uuid(), :code, 'Add their own skills and achievements',
                'List their skills and achievements on their profile, and send them for review.',
                'Personal use', 'portfolio', true)
        """),
        {"code": CODE},
    )
    connection.execute(
        sa.text("""
            INSERT INTO role_permissions (role_id, permission_id)
            SELECT r.id, added.id
            FROM roles r
            JOIN role_permissions rp ON rp.role_id = r.id
            JOIN permissions held ON held.id = rp.permission_id
                AND held.code = 'personal.use'
            JOIN permissions added ON added.code = :code
            WHERE r.code <> 'ADMIN'
        """),
        {"code": CODE},
    )


def downgrade() -> None:
    connection = op.get_bind()
    op.execute("LOCK TABLE roles, permissions, role_permissions IN EXCLUSIVE MODE")
    connection.execute(
        sa.text("""
            DELETE FROM role_permissions
            WHERE permission_id IN (SELECT id FROM permissions WHERE code = :code)
        """),
        {"code": CODE},
    )
    connection.execute(
        sa.text("DELETE FROM permissions WHERE code = :code"), {"code": CODE}
    )
