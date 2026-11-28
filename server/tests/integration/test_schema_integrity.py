"""Live PostgreSQL proof for canonical metadata, foreign keys and hierarchy links."""

import uuid

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import delete, inspect, select, text
from sqlalchemy.exc import IntegrityError

from app.db.base import Base
from app.db.models import register_models
from app.modules.feedback.models import (
    FeedbackAnswer,
    FeedbackFormVersion,
    FeedbackQuestion,
    FeedbackSubmission,
)
from app.modules.users.models import User

pytestmark = pytest.mark.asyncio


async def test_migrated_schema_matches_the_complete_model_registry(db_session):
    register_models()

    def compare(db):
        connection = db.connection()
        context = MigrationContext.configure(
            connection,
            opts={"compare_type": True},
        )
        differences = compare_metadata(context, Base.metadata)
        assert not differences, repr(differences)

    await db_session.run_sync(compare)


async def test_feedback_answers_require_the_submission_form_version(db_session):
    register_models()
    user = User(
        email="feedback-integrity@example.test",
        username="feedback-integrity",
        password_hash="unused-in-schema-test",
    )
    first_form = FeedbackFormVersion(version=90001, status="ARCHIVED")
    second_form = FeedbackFormVersion(version=90002, status="ARCHIVED")
    db_session.add_all([user, first_form, second_form])
    await db_session.flush()
    first_question = FeedbackQuestion(
        form_version_id=first_form.id,
        question_type="RATING",
        prompt="First",
        position=1,
    )
    second_question = FeedbackQuestion(
        form_version_id=second_form.id,
        question_type="RATING",
        prompt="Second",
        position=1,
    )
    submission = FeedbackSubmission(
        user_id=user.id,
        form_version_id=first_form.id,
        request_id=uuid.uuid4(),
        role_code="AUTHENTICATED_USER",
    )
    db_session.add_all([first_question, second_question, submission])
    await db_session.flush()
    for version_id, foreign_key in (
        (first_form.id, "fk_feedback_answer_question_version"),
        (second_form.id, "fk_feedback_answer_submission_version"),
    ):
        with pytest.raises(IntegrityError, match=foreign_key):
            async with db_session.begin_nested():
                db_session.add(
                    FeedbackAnswer(
                        submission_id=submission.id,
                        question_id=second_question.id,
                        form_version_id=version_id,
                        rating_value=4,
                    )
                )
                await db_session.flush()

    answer = FeedbackAnswer(
        submission_id=submission.id,
        question_id=first_question.id,
        form_version_id=first_form.id,
        rating_value=4,
    )
    db_session.add(answer)
    await db_session.flush()
    assert (
        await db_session.scalar(
            select(FeedbackAnswer.id).where(
                FeedbackAnswer.submission_id == submission.id
            )
        )
        == answer.id
    )
    with pytest.raises(IntegrityError, match="fk_feedback_answer_question_version"):
        async with db_session.begin_nested():
            await db_session.execute(
                delete(FeedbackQuestion).where(FeedbackQuestion.id == first_question.id)
            )
    await db_session.execute(
        delete(FeedbackSubmission).where(FeedbackSubmission.id == submission.id)
    )
    assert (
        await db_session.scalar(
            select(FeedbackAnswer.id).where(
                FeedbackAnswer.submission_id == submission.id
            )
        )
        is None
    )


async def test_all_canonical_foreign_keys_are_validated_and_have_no_orphans(db_session):
    register_models()
    unvalidated = list(
        await db_session.execute(
            text(
                "SELECT conrelid::regclass::text, conname FROM pg_constraint WHERE connamespace='public'::regnamespace AND NOT convalidated"
            )
        )
    )
    assert not unvalidated

    def constraints(db):
        connection = db.connection()
        inspector = inspect(connection)
        quote = connection.dialect.identifier_preparer.quote
        checked = 0
        for table_name in Base.metadata.tables:
            for fk in inspector.get_foreign_keys(table_name):
                # PostgreSQL's MATCH SIMPLE permits a composite link with any
                # NULL part. Check the same non-NULL rows the FK protects.
                populated = " AND ".join(
                    f"source.{quote(column)} IS NOT NULL"
                    for column in fk["constrained_columns"]
                )
                matches = " AND ".join(
                    f"source.{quote(source)}=target.{quote(target)}"
                    for source, target in zip(
                        fk["constrained_columns"], fk["referred_columns"], strict=True
                    )
                )
                count = connection.scalar(
                    text(
                        f"SELECT count(*) FROM {quote(table_name)} source WHERE {populated} AND NOT EXISTS (SELECT 1 FROM {quote(fk['referred_table'])} target WHERE {matches})"
                    )
                )
                assert count == 0, f"Orphans under {table_name}.{fk['name']}"
                checked += 1
        assert checked > 0

    await db_session.run_sync(constraints)


async def test_location_hierarchy_has_no_cycles(db_session):
    cycles = await db_session.scalar(
        text("""
        WITH RECURSIVE ancestry AS (
          SELECT id, parent_id, ARRAY[id] AS visited, false AS cycle
          FROM locations
          UNION ALL
          SELECT parent.id, parent.parent_id, ancestry.visited || parent.id,
                 parent.id = ANY(ancestry.visited)
          FROM ancestry JOIN locations parent ON parent.id = ancestry.parent_id
          WHERE NOT ancestry.cycle
        ) SELECT count(*) FROM ancestry WHERE cycle
    """)
    )
    assert cycles == 0
