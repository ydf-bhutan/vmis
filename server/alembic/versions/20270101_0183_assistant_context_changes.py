"""Remember where a Vimo chat was summarized or cleared."""

import sqlalchemy as sa

from alembic import op

revision = "20270101_0183"
down_revision = "20270101_0182"
branch_labels = depends_on = None

TABLE = "assistant_conversation_turns"
CONSTRAINT = "ck_assistant_turn_context_change"


def upgrade() -> None:
    op.add_column(TABLE, sa.Column("context_change", sa.String(16)))
    op.create_check_constraint(
        CONSTRAINT, TABLE, "context_change IN ('compacting', 'compacted', 'cleared')"
    )


def downgrade() -> None:
    op.drop_constraint(CONSTRAINT, TABLE, type_="check")
    op.drop_column(TABLE, "context_change")
