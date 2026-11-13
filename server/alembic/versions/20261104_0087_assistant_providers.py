"""Add OpenRouter and Groq as built-in Vimo providers."""

from alembic import op

revision = "20261104_0087"
down_revision = "20261104_0086"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_assistant_settings_provider", "assistant_settings", type_="check"
    )
    op.create_check_constraint(
        "ck_assistant_settings_provider",
        "assistant_settings",
        "provider IN ('openai','anthropic','gemini','ollama','compatible','openrouter','groq')",
    )
    op.drop_constraint(
        "ck_assistant_credentials_provider", "assistant_credentials", type_="check"
    )
    op.create_check_constraint(
        "ck_assistant_credentials_provider",
        "assistant_credentials",
        "provider IN ('openai','anthropic','gemini','compatible','openrouter','groq')",
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; provider settings and keys must be preserved."
    )
