"""Add confirmed Vimo actions and the agent capability grants; retire shortlisting.

Grants preserve current eligibility: personal tools and confirmed actions follow
the existing guidance grant, coordination follows managed-event access. Vimo
shortlisting is removed; manual shortlisting keeps its own permissions.
"""

import sqlalchemy as sa

from alembic import op

revision = "20261218_0171"
down_revision = "20261218_0170"
branch_labels = depends_on = None

GRANTS = (
    ("assistant.personal.use", "Use Vimo personal assistance"),
    ("assistant.coordination.use", "Use Vimo event coordination"),
    ("assistant.actions.use", "Confirm changes proposed by Vimo"),
)
SHORTLISTING = "assistant.shortlisting.use"


def _strip_capabilities(*names: str) -> None:
    op.execute(
        sa.text("""
            UPDATE assistant_settings SET disabled_capabilities = COALESCE(
                (SELECT json_agg(value) FROM json_array_elements_text(disabled_capabilities) value
                 WHERE value <> ALL(:names)),
                '[]'::json
            )
        """).bindparams(sa.bindparam("names", list(names), type_=sa.ARRAY(sa.Text)))
    )


def upgrade() -> None:
    op.create_table(
        "assistant_actions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("conversation_id", sa.Uuid(), nullable=False),
        sa.Column("turn_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(64), nullable=False),
        sa.Column("arguments", sa.JSON(), nullable=False),
        sa.Column("preview", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("result", sa.JSON(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["conversation_id", "turn_id"],
            [
                "assistant_conversation_turns.conversation_id",
                "assistant_conversation_turns.id",
            ],
            ondelete="CASCADE",
            name="fk_assistant_actions_turn",
        ),
        sa.CheckConstraint(
            "status IN ('pending','executing','completed','failed','cancelled')",
            name="ck_assistant_actions_status",
        ),
    )
    op.create_index(
        "ix_assistant_actions_turn", "assistant_actions", ["conversation_id", "turn_id"]
    )
    op.create_index(
        "ix_assistant_actions_owner_status", "assistant_actions", ["owner_id", "status"]
    )

    for code, name in GRANTS:
        op.execute(
            sa.text("""
                INSERT INTO permissions (id, code, name, description, category, module, is_active)
                VALUES (gen_random_uuid(), :code, :name, :name, 'Vimo', 'assistant', true)
                ON CONFLICT (code) DO NOTHING
            """).bindparams(code=code, name=name)
        )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE EXISTS (
            SELECT 1 FROM role_permissions rp
            JOIN permissions existing ON existing.id = rp.permission_id
            WHERE rp.role_id = r.id AND existing.is_active AND (
                (p.code IN ('assistant.personal.use', 'assistant.actions.use')
                    AND existing.code = 'assistant.guidance.use')
                OR (p.code = 'assistant.coordination.use'
                    AND existing.code = 'events.organize')
            )
        )
        ON CONFLICT DO NOTHING
    """)

    op.execute(
        sa.text("""
            DELETE FROM role_permissions WHERE permission_id IN (
                SELECT id FROM permissions WHERE code = :code
            )
        """).bindparams(code=SHORTLISTING)
    )
    op.execute(
        sa.text("DELETE FROM permissions WHERE code = :code").bindparams(
            code=SHORTLISTING
        )
    )
    _strip_capabilities("shortlisting")


def downgrade() -> None:
    _strip_capabilities("personal", "coordination", "actions")
    op.execute(
        sa.text("""
            INSERT INTO permissions (id, code, name, description, category, module, is_active)
            VALUES (gen_random_uuid(), :code, 'Use Vimo volunteer shortlisting',
                    'Use Vimo volunteer shortlisting', 'Vimo', 'assistant', true)
            ON CONFLICT (code) DO NOTHING
        """).bindparams(code=SHORTLISTING)
    )
    op.execute("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE p.code = 'assistant.shortlisting.use' AND EXISTS (
            SELECT 1 FROM role_permissions rp
            JOIN permissions existing ON existing.id = rp.permission_id
            WHERE rp.role_id = r.id AND existing.is_active AND existing.code IN
                ('volunteers.view_all', 'volunteers.view_scoped', 'coordinators.assignments_view')
        )
        ON CONFLICT DO NOTHING
    """)
    codes = sa.bindparam("codes", [code for code, _ in GRANTS], expanding=True)
    op.execute(
        sa.text("""
            DELETE FROM role_permissions WHERE permission_id IN (
                SELECT id FROM permissions WHERE code IN :codes
            )
        """).bindparams(codes)
    )
    op.execute(
        sa.text("DELETE FROM permissions WHERE code IN :codes").bindparams(codes)
    )
    op.drop_index("ix_assistant_actions_owner_status", table_name="assistant_actions")
    op.drop_index("ix_assistant_actions_turn", table_name="assistant_actions")
    op.drop_table("assistant_actions")
