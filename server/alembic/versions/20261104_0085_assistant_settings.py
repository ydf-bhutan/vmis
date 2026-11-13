"""Add Vimo provider settings and dedicated administrator permissions."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261104_0085"
down_revision = "20261103_0084"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_chat_rate_limits",
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.CheckConstraint("request_count > 0", name="ck_assistant_chat_rate_count"),
    )
    op.create_table(
        "assistant_settings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(32), nullable=False),
        sa.Column("model", sa.String(120), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "id = 1 AND version > 0", name="ck_assistant_settings_singleton"
        ),
        sa.CheckConstraint(
            "provider IN ('openai','anthropic','gemini','ollama','compatible')",
            name="ck_assistant_settings_provider",
        ),
    )
    bind = op.get_bind()
    for code, name in (
        ("assistant.settings.read", "View Vimo settings"),
        ("assistant.settings.update", "Manage Vimo settings"),
    ):
        bind.execute(
            sa.text(
                "INSERT INTO permissions (id,code,name,description,category,module,is_active) VALUES (:id,:code,:name,:description,'Organization & Administration','assistant',true) ON CONFLICT (code) DO NOTHING"
            ),
            {
                "id": uuid.uuid4(),
                "code": code,
                "name": name,
                "description": "Configure Vimo model access.",
            },
        )
        bind.execute(
            sa.text(
                "INSERT INTO role_permissions (role_id,permission_id) SELECT r.id,p.id FROM roles r CROSS JOIN permissions p WHERE r.code='ADMIN' AND p.code=:code ON CONFLICT DO NOTHING"
            ),
            {"code": code},
        )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; assistant settings and grants must be preserved."
    )
