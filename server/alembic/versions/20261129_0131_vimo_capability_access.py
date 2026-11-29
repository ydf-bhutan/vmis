"""Add Vimo rollout controls and assignable capability grants."""

import sqlalchemy as sa

from alembic import op

revision = "20261129_0131"
down_revision = "20261129_0130"
branch_labels = depends_on = None

GRANTS = (
    ("assistant.guidance.use", "Use Vimo platform guidance"),
    ("assistant.shortlisting.use", "Use Vimo volunteer shortlisting"),
    ("assistant.reporting.use", "Use Vimo reporting"),
)


def upgrade() -> None:
    op.add_column(
        "assistant_settings",
        sa.Column(
            "disabled_capabilities", sa.JSON(), server_default="[]", nullable=False
        ),
    )
    for code, name in GRANTS:
        op.execute(
            sa.text("""
                INSERT INTO permissions (id, code, name, description, category, module, is_active)
                VALUES (gen_random_uuid(), :code, :name, :name, 'Vimo', 'assistant', true)
                ON CONFLICT (code) DO NOTHING
            """).bindparams(code=code, name=name)
        )
    # Preserve existing eligibility at rollout. Administrators can revoke the new grants independently.
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE p.code = 'assistant.guidance.use'
           OR (p.code IN ('assistant.shortlisting.use', 'assistant.reporting.use') AND EXISTS (
                SELECT 1 FROM role_permissions rp
                JOIN permissions existing ON existing.id = rp.permission_id
                WHERE rp.role_id = r.id AND existing.is_active AND (
                    (p.code = 'assistant.shortlisting.use' AND existing.code IN
                        ('volunteers.view_all', 'volunteers.view_scoped', 'coordinators.assignments_view'))
                    OR (p.code = 'assistant.reporting.use' AND existing.code = 'reports.view')
                )
           ))
        ON CONFLICT DO NOTHING
    """)


def downgrade() -> None:
    op.execute("""
        DELETE FROM role_permissions WHERE permission_id IN (
            SELECT id FROM permissions WHERE code IN (
                'assistant.guidance.use', 'assistant.shortlisting.use', 'assistant.reporting.use'
            )
        )
    """)
    op.execute("""
        DELETE FROM permissions WHERE code IN (
            'assistant.guidance.use', 'assistant.shortlisting.use', 'assistant.reporting.use'
        )
    """)
    op.drop_column("assistant_settings", "disabled_capabilities")
