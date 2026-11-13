"""Add user-reviewed Vimo name-change proposals."""

import sqlalchemy as sa

from alembic import op

revision = "20261105_0089"
down_revision = "20261104_0088"
branch_labels = depends_on = None


def upgrade():
    op.create_table(
        "assistant_name_proposals",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "actor_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "target_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original", sa.JSON(), nullable=False),
        sa.Column("proposed", sa.JSON(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint(
            "status IN ('pending','applied','rejected')",
            name="ck_assistant_name_proposal_status",
        ),
    )
    op.create_index(
        "ix_assistant_name_proposals_actor_user_id",
        "assistant_name_proposals",
        ["actor_user_id"],
    )


def downgrade():
    raise RuntimeError(
        "Restore a verified backup; assistant proposals must be preserved."
    )
