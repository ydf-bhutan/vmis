"""Keep each Vimo provider's model when switching providers."""

import sqlalchemy as sa

from alembic import op

revision = "20261104_0088"
down_revision = "20261104_0087"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_provider_models",
        sa.Column("provider", sa.String(32), primary_key=True),
        sa.Column("model", sa.String(120), nullable=False),
        sa.CheckConstraint(
            "provider IN ('openai','anthropic','gemini','ollama','compatible','openrouter','groq')",
            name="ck_assistant_provider_models_provider",
        ),
    )
    op.execute(
        "INSERT INTO assistant_provider_models (provider, model) SELECT provider, model FROM assistant_settings"
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; saved provider models must be preserved."
    )
