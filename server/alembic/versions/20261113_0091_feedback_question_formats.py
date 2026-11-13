"""Add configurable feedback question formats.

Revision ID: 20261113_0091
"""

import sqlalchemy as sa

from alembic import op

revision = "20261113_0091"
down_revision = "20261113_0090"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("feedback_questions", sa.Column("config", sa.JSON(), nullable=True))
    op.add_column(
        "feedback_answers", sa.Column("selected_options", sa.JSON(), nullable=True)
    )
    op.drop_constraint(
        "ck_feedback_questions_type", "feedback_questions", type_="check"
    )
    op.drop_constraint(
        "ck_feedback_questions_configuration", "feedback_questions", type_="check"
    )
    op.drop_constraint("ck_feedback_answers_value", "feedback_answers", type_="check")
    op.create_check_constraint(
        "ck_feedback_questions_type",
        "feedback_questions",
        "question_type IN ('RATING','TEXT','LINEAR_SCALE','MULTIPLE_CHOICE','CHECKBOX','SHORT_ANSWER','PARAGRAPH')",
    )
    op.create_check_constraint(
        "ck_feedback_questions_configuration",
        "feedback_questions",
        "(question_type IN ('TEXT','SHORT_ANSWER','PARAGRAPH') AND text_limit BETWEEN 1 AND 5000 AND metric_key IS NULL) OR (question_type = 'RATING' AND text_limit IS NULL) OR (question_type IN ('LINEAR_SCALE','MULTIPLE_CHOICE','CHECKBOX') AND text_limit IS NULL AND metric_key IS NULL)",
    )
    op.create_check_constraint(
        "ck_feedback_answers_value",
        "feedback_answers",
        "(rating_value IS NOT NULL AND rating_value BETWEEN 0 AND 10 AND text_value IS NULL AND selected_options IS NULL) OR (rating_value IS NULL AND text_value IS NOT NULL AND length(btrim(text_value)) > 0 AND selected_options IS NULL) OR (rating_value IS NULL AND text_value IS NULL AND selected_options IS NOT NULL)",
    )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.execute(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM feedback_questions WHERE question_type NOT IN ('RATING','TEXT')) OR EXISTS (SELECT 1 FROM feedback_answers WHERE selected_options IS NOT NULL OR rating_value NOT BETWEEN 1 AND 5)"
        )
    ).scalar():
        raise RuntimeError("Cannot downgrade while feedback uses new question formats")
    op.drop_constraint("ck_feedback_answers_value", "feedback_answers", type_="check")
    op.drop_constraint(
        "ck_feedback_questions_configuration", "feedback_questions", type_="check"
    )
    op.drop_constraint(
        "ck_feedback_questions_type", "feedback_questions", type_="check"
    )
    op.create_check_constraint(
        "ck_feedback_questions_type",
        "feedback_questions",
        "question_type IN ('RATING','TEXT')",
    )
    op.create_check_constraint(
        "ck_feedback_questions_configuration",
        "feedback_questions",
        "(question_type = 'TEXT' AND text_limit BETWEEN 1 AND 5000 AND metric_key IS NULL) OR (question_type = 'RATING' AND text_limit IS NULL)",
    )
    op.create_check_constraint(
        "ck_feedback_answers_value",
        "feedback_answers",
        "(rating_value BETWEEN 1 AND 5 AND text_value IS NULL) OR (rating_value IS NULL AND text_value IS NOT NULL AND length(btrim(text_value)) > 0)",
    )
    op.drop_column("feedback_answers", "selected_options")
    op.drop_column("feedback_questions", "config")
