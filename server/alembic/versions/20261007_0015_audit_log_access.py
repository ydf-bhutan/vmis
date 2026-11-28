"""Dedicated administrator permission for retained audit history."""

from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision = "20261007_0015"
down_revision = "20261007_0014"
branch_labels = depends_on = None


def upgrade():
    op.create_index("ix_audit_time_id", "audit_logs", ["created_at", "id"])
    op.create_index("ix_audit_action_time", "audit_logs", ["action", "created_at"])
    db = op.get_bind()
    db.execute(
        sa.text(
            "INSERT INTO permissions (id,code,name,description,category,module) VALUES (:id,'audit_logs.read','View audit logs','Read retained audit history and deletion reasons','Audit Logs','audit_logs') ON CONFLICT (code) DO UPDATE SET is_active=true"
        ),
        {"id": uuid4()},
    )
    db.execute(
        sa.text(
            "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code='audit_logs.read' ON CONFLICT DO NOTHING"
        )
    )


def downgrade():
    op.drop_index("ix_audit_action_time", table_name="audit_logs")
    op.drop_index("ix_audit_time_id", table_name="audit_logs")
    op.get_bind().execute(
        sa.text("UPDATE permissions SET is_active=false WHERE code='audit_logs.read'")
    )
