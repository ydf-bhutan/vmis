"""Store individual event audience targets."""

import sqlalchemy as sa

from alembic import op

revision = "20261119_0111"
down_revision = "20261119_0110"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "event_audience_users",
        sa.Column(
            "event_id",
            sa.Uuid(),
            sa.ForeignKey("events.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
    )
    op.create_index(
        "ix_event_audience_users_user_id", "event_audience_users", ["user_id"]
    )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'APPLICANT' AND p.code = 'activities.read'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions rp
        USING roles r, permissions p
        WHERE rp.role_id = r.id AND rp.permission_id = p.id
          AND r.code = 'APPLICANT' AND p.code = 'activities.read'
    """)
    op.drop_table("event_audience_users")
