"""Let administrators change and switch off the platform guides that Vimo uses."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20270101_0182"
down_revision = "20270101_0181"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "knowledge_guides",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("guide_id", sa.String(80), nullable=False, unique=True),
        sa.Column(
            "is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False
        ),
        sa.Column(
            "is_edited", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("base_version", sa.Integer(), nullable=False),
        sa.Column("revision", sa.Integer(), server_default="1", nullable=False),
        sa.Column(
            "updated_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_table(
        "knowledge_guide_vectors",
        sa.Column("text_hash", sa.String(64), primary_key=True),
        sa.Column("embedding", postgresql.ARRAY(sa.REAL()), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("knowledge_guide_vectors")
    op.drop_table("knowledge_guides")
