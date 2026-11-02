"""Add structured ratings to event feedback."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0077"
down_revision = "20261102_0076"
branch_labels = depends_on = None


def upgrade() -> None:
    op.alter_column(
        "event_feedback",
        "content",
        existing_type=sa.String(length=2000),
        nullable=True,
    )
    op.drop_constraint("ck_event_feedback_content", "event_feedback", type_="check")
    op.create_check_constraint(
        "ck_event_feedback_content",
        "event_feedback",
        "content IS NULL OR length(btrim(content)) BETWEEN 1 AND 2000",
    )
    for name in (
        "overall_rating",
        "organization_rating",
        "relevance_rating",
        "safety_rating",
    ):
        op.add_column("event_feedback", sa.Column(name, sa.Integer(), nullable=True))
        op.create_check_constraint(
            f"ck_event_feedback_{name}",
            "event_feedback",
            f"{name} IS NULL OR {name} BETWEEN 1 AND 5",
        )


def downgrade() -> None:
    connection = op.get_bind()
    has_commentless_feedback = connection.scalar(
        sa.text("SELECT EXISTS (SELECT 1 FROM event_feedback WHERE content IS NULL)")
    )
    if has_commentless_feedback:
        raise RuntimeError(
            "Cannot downgrade event feedback while commentless responses exist"
        )
    op.drop_constraint("ck_event_feedback_content", "event_feedback", type_="check")
    for name in (
        "overall_rating",
        "organization_rating",
        "relevance_rating",
        "safety_rating",
    ):
        op.drop_constraint(f"ck_event_feedback_{name}", "event_feedback", type_="check")
        op.drop_column("event_feedback", name)
    op.create_check_constraint(
        "ck_event_feedback_content",
        "event_feedback",
        "length(btrim(content)) BETWEEN 1 AND 2000",
    )
    op.alter_column(
        "event_feedback",
        "content",
        existing_type=sa.String(length=2000),
        nullable=False,
    )
