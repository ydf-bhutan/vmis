"""Add configurable event feedback questions and answers."""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "20261102_0078"
down_revision = "20261102_0077"
branch_labels = depends_on = None


def upgrade() -> None:
    op.add_column(
        "events",
        sa.Column(
            "feedback_questions",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "event_feedback",
        sa.Column(
            "custom_answers",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("event_feedback", "custom_answers")
    op.drop_column("events", "feedback_questions")
