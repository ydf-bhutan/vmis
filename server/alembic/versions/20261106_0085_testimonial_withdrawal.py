"""Allow owners to withdraw testimonials while retaining moderation history."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261106_0085"
down_revision = "20261103_0084"
branch_labels = depends_on = None


def replace_status_constraints(*, withdrawn: bool) -> None:
    statuses = "'PENDING','PUBLISHED','REJECTED','UNPUBLISHED'"
    if withdrawn:
        statuses += ",'WITHDRAWN'"
    for table, name, field, nullable in (
        ("testimonials", "ck_testimonials_status", "status", False),
        (
            "testimonial_status_events",
            "ck_testimonial_events_from_status",
            "from_status",
            True,
        ),
        (
            "testimonial_status_events",
            "ck_testimonial_events_to_status",
            "to_status",
            False,
        ),
    ):
        condition = f"{field} IN ({statuses})"
        if nullable:
            condition = f"{field} IS NULL OR {condition}"
        op.drop_constraint(name, table, type_="check")
        op.create_check_constraint(name, table, condition)


def upgrade() -> None:
    replace_status_constraints(withdrawn=True)
    connection = op.get_bind()
    connection.execute(
        sa.text("""
        INSERT INTO permissions (id, code, name, description, category, module, is_active)
        VALUES (:id, 'testimonials.withdraw_own', 'Withdraw own testimonials',
                'Withdraw your own testimonial from review and public display while retaining its history.',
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
          AND p.code = 'testimonials.withdraw_own'
        ON CONFLICT DO NOTHING
        """)
    )


def downgrade() -> None:
    if op.get_bind().scalar(
        sa.text("""
        SELECT EXISTS (SELECT 1 FROM testimonials WHERE status = 'WITHDRAWN')
            OR EXISTS (SELECT 1 FROM testimonial_status_events
                       WHERE from_status = 'WITHDRAWN' OR to_status = 'WITHDRAWN')
        """)
    ):
        raise RuntimeError("Cannot discard retained testimonial withdrawal history")
    replace_status_constraints(withdrawn=False)
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id IN "
        "(SELECT id FROM permissions WHERE code = 'testimonials.withdraw_own')"
    )
    op.execute("DELETE FROM permissions WHERE code = 'testimonials.withdraw_own'")
