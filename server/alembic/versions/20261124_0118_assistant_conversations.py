"""Persist private Vimo conversations and bounded model memory."""

import sqlalchemy as sa

from alembic import op

revision = "20261124_0118"
down_revision = "20261124_0117"
branch_labels = depends_on = None


def upgrade() -> None:
    op.create_table(
        "assistant_conversations",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_turn", sa.Integer(), nullable=False),
        sa.Column("active_turn_id", sa.Uuid()),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("summary", sa.Text()),
        sa.Column("summarized_through", sa.Integer(), nullable=False),
    )
    op.create_index(
        "ix_assistant_conversations_owner_updated",
        "assistant_conversations",
        ["owner_id", "updated_at", "id"],
    )
    op.create_table(
        "assistant_conversation_turns",
        sa.Column(
            "conversation_id",
            sa.Uuid(),
            sa.ForeignKey("assistant_conversations.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("answer", sa.Text()),
        sa.Column("evidence", sa.JSON()),
        sa.Column(
            "proposal_id",
            sa.Uuid(),
            sa.ForeignKey("assistant_name_proposals.id", ondelete="SET NULL"),
        ),
        sa.UniqueConstraint(
            "conversation_id", "position", name="uq_assistant_turn_position"
        ),
    )
    op.create_index(
        "ix_assistant_conversation_turns_proposal_id",
        "assistant_conversation_turns",
        ["proposal_id"],
    )


def downgrade() -> None:
    if (
        op.get_bind()
        .execute(sa.text("SELECT 1 FROM assistant_conversations LIMIT 1"))
        .first()
    ):
        raise RuntimeError("Downgrade would discard saved Vimo conversations")
    op.drop_table("assistant_conversation_turns")
    op.drop_table("assistant_conversations")
