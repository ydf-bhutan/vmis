"""Enable scoped membership review for Dzongkhag coordinators."""

from alembic import op

revision = "20261117_0100"
down_revision = "20261117_0099"
branch_labels = depends_on = None


def upgrade() -> None:
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'DZONGKHAG_COORDINATOR'
          AND p.code IN ('organizations.memberships.read_scoped', 'organizations.memberships.review')
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup before reversing coordinator permissions."
    )
