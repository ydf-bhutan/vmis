"""Allow authenticated feedback submitters while preserving role cohorts."""

import sqlalchemy as sa

from alembic import op

revision = "20261104_0087_feedback"
down_revision = "20261103_0086"
branch_labels = depends_on = None

CONSTRAINT = "ck_feedback_submissions_role"
QUESTION_CONSTRAINT = "ck_feedback_questions_configuration"
OLD_ROLES = "role_code IN ('VOLUNTEER','CLUSTER_COORDINATOR','DZONGKHAG_COORDINATOR')"
NEW_ROLES = (
    "role_code IN "
    "('AUTHENTICATED_USER','VOLUNTEER','CLUSTER_COORDINATOR',"
    "'DZONGKHAG_COORDINATOR')"
)


def upgrade() -> None:
    op.drop_constraint(CONSTRAINT, "feedback_submissions", type_="check")
    op.create_check_constraint(CONSTRAINT, "feedback_submissions", NEW_ROLES)
    op.drop_constraint(QUESTION_CONSTRAINT, "feedback_questions", type_="check")
    op.create_check_constraint(
        QUESTION_CONSTRAINT,
        "feedback_questions",
        "(question_type = 'TEXT' AND text_limit BETWEEN 1 AND 5000 "
        "AND metric_key IS NULL) OR "
        "(question_type = 'RATING' AND text_limit IS NULL)",
    )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(
        sa.text(
            "SELECT EXISTS ("
            "SELECT 1 FROM feedback_submissions "
            "WHERE role_code = 'AUTHENTICATED_USER')"
        )
    ):
        raise RuntimeError(
            "Cannot restore the former feedback role constraint after "
            "authenticated-user feedback has been submitted"
        )
    if connection.scalar(
        sa.text(
            "SELECT EXISTS ("
            "SELECT 1 FROM feedback_questions "
            "WHERE question_type = 'TEXT' AND text_limit < 50)"
        )
    ):
        raise RuntimeError(
            "Cannot restore the former feedback character-limit constraint "
            "while a text question allows fewer than 50 characters"
        )
    op.drop_constraint(CONSTRAINT, "feedback_submissions", type_="check")
    op.create_check_constraint(CONSTRAINT, "feedback_submissions", OLD_ROLES)
    op.drop_constraint(QUESTION_CONSTRAINT, "feedback_questions", type_="check")
    op.create_check_constraint(
        QUESTION_CONSTRAINT,
        "feedback_questions",
        "(question_type = 'TEXT' AND text_limit BETWEEN 50 AND 5000 "
        "AND metric_key IS NULL) OR "
        "(question_type = 'RATING' AND text_limit IS NULL)",
    )
