"""Make event rating questions configurable through feedback questions."""

import sqlalchemy as sa

from alembic import op

revision = "20261106_0085_event"
down_revision = "20261103_0084"
branch_labels = depends_on = None

DEFAULT_QUESTIONS = """[
  {"id":"00000000-0000-4000-8000-000000000001","prompt":"Overall experience","response_type":"RATING","required":true,"options":[],"rating_max":5},
  {"id":"00000000-0000-4000-8000-000000000002","prompt":"Event organization","response_type":"RATING","required":true,"options":[],"rating_max":5},
  {"id":"00000000-0000-4000-8000-000000000003","prompt":"Activity relevance","response_type":"RATING","required":true,"options":[],"rating_max":5},
  {"id":"00000000-0000-4000-8000-000000000004","prompt":"Feeling safe and supported","response_type":"RATING","required":true,"options":[],"rating_max":5}
]"""


def upgrade() -> None:
    connection = op.get_bind()
    connection.execute(
        sa.text(
            """
            UPDATE events
            SET feedback_questions = CAST(:defaults AS jsonb) || feedback_questions
            WHERE NOT EXISTS (
                SELECT 1
                FROM jsonb_array_elements(feedback_questions) AS question
                WHERE question->>'id' = '00000000-0000-4000-8000-000000000001'
            )
            AND EXISTS (
                SELECT 1
                FROM event_feedback AS feedback
                WHERE feedback.event_id = events.id
                  AND (
                    feedback.overall_rating IS NOT NULL
                    OR feedback.organization_rating IS NOT NULL
                    OR feedback.relevance_rating IS NOT NULL
                    OR feedback.safety_rating IS NOT NULL
                  )
            )
            """
        ),
        {"defaults": DEFAULT_QUESTIONS},
    )
    connection.execute(
        sa.text(
            """
            UPDATE event_feedback
            SET custom_answers = jsonb_strip_nulls(jsonb_build_object(
                '00000000-0000-4000-8000-000000000001', overall_rating,
                '00000000-0000-4000-8000-000000000002', organization_rating,
                '00000000-0000-4000-8000-000000000003', relevance_rating,
                '00000000-0000-4000-8000-000000000004', safety_rating
            )) || custom_answers
            """
        )
    )


def downgrade() -> None:
    # Keep feedback definitions and answers intact: organizers may have edited
    # the default questions or collected ratings on a different scale.
    pass
