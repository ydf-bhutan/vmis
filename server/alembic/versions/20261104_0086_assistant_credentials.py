"""Store encrypted Vimo provider credentials."""

import sqlalchemy as sa

from alembic import op

revision = "20261104_0086"
down_revision = "20261104_0085"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_credentials",
        sa.Column("provider", sa.String(32), primary_key=True),
        sa.Column("ciphertext", sa.LargeBinary(), nullable=False),
        sa.CheckConstraint(
            "provider IN ('openai','anthropic','gemini','compatible')",
            name="ck_assistant_credentials_provider",
        ),
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a verified backup; provider credentials must be preserved."
    )
