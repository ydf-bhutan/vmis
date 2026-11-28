"""Allow 300-word additional event feedback comments."""

import sqlalchemy as sa

from alembic import op

revision = "20261106_0086_event"
down_revision = "20261106_0085_event"
branch_labels = depends_on = None


def upgrade() -> None:
    op.drop_constraint("ck_event_feedback_content", "event_feedback", type_="check")
    op.alter_column(
        "event_feedback",
        "content",
        existing_type=sa.String(length=2000),
        type_=sa.String(length=30000),
        existing_nullable=True,
    )
    op.create_check_constraint(
        "ck_event_feedback_content",
        "event_feedback",
        "content IS NULL OR length(btrim(content)) BETWEEN 1 AND 30000",
    )


def downgrade() -> None:
    connection = op.get_bind()
    has_long_feedback = connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM event_feedback WHERE length(content) > 2000)"
        )
    )
    if has_long_feedback:
        raise RuntimeError(
            "Cannot downgrade while feedback comments exceed 2,000 characters"
        )
    op.drop_constraint("ck_event_feedback_content", "event_feedback", type_="check")
    op.alter_column(
        "event_feedback",
        "content",
        existing_type=sa.String(length=30000),
        type_=sa.String(length=2000),
        existing_nullable=True,
    )
    op.create_check_constraint(
        "ck_event_feedback_content",
        "event_feedback",
        "content IS NULL OR length(btrim(content)) BETWEEN 1 AND 2000",
    )
