"""Give administrators explicit direct event certificate issuance authority."""

import sqlalchemy as sa

from alembic import op

revision = "20261218_0167"
down_revision = "20261217_0166"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "event_certificate_requests",
        sa.Column(
            "issued_directly", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
    )
    op.create_check_constraint(
        "ck_certificate_request_direct",
        "event_certificate_requests",
        "NOT issued_directly OR "
        "(decision = 'APPROVED' AND decided_by_user_id = requested_by_user_id)",
    )
    op.execute("""
        INSERT INTO permissions (id, code, name, category, module, is_active)
        VALUES (gen_random_uuid(), 'certificates.issue_events',
                'Issue event certificates directly', 'Events & Reports', 'certificates', true)
        ON CONFLICT (code) DO NOTHING
    """)
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code = 'certificates.issue_events'
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions WHERE permission_id IN
            (SELECT id FROM permissions WHERE code = 'certificates.issue_events')
    """)
    op.execute("DELETE FROM permissions WHERE code = 'certificates.issue_events'")
    op.drop_constraint("ck_certificate_request_direct", "event_certificate_requests")
    op.drop_column("event_certificate_requests", "issued_directly")
