"""Refine required fields on the untouched default feedback form."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261103_0086"
down_revision = "20261103_0085"
branch_labels = depends_on = None

DEFAULT_PROMPTS = {
    "How would you rate your overall experience using VMIS?",
    "How easy is it to navigate and find information on VMIS?",
    "How satisfied are you with the features provided by VMIS?",
    "How would you rate the performance and reliability of VMIS?",
    "How useful is VMIS in supporting your volunteering or coordination activities?",
    "What do you like most about VMIS?",
    "What difficulties have you experienced while using VMIS?",
    "What improvements or additional features would you suggest?",
    "Do you have any other comments or suggestions?",
}


def _questions(connection, form_id):
    return list(
        connection.execute(
            sa.text("""
                SELECT question_key, question_type, prompt, is_required,
                       is_active, position, text_limit, metric_key
                FROM feedback_questions
                WHERE form_version_id = :form_id
                ORDER BY position
            """),
            {"form_id": form_id},
        ).mappings()
    )


def upgrade() -> None:
    connection = op.get_bind()
    published = (
        connection.execute(
            sa.text("""
            SELECT id, version
            FROM feedback_form_versions
            WHERE status = 'PUBLISHED'
        """)
        )
        .mappings()
        .first()
    )
    if published is None or published["version"] != 1:
        return
    if connection.scalar(
        sa.text(
            "SELECT EXISTS (SELECT 1 FROM feedback_form_versions WHERE status = 'DRAFT')"
        )
    ):
        return

    questions = _questions(connection, published["id"])
    if (
        len(questions) != len(DEFAULT_PROMPTS)
        or {question["prompt"] for question in questions} != DEFAULT_PROMPTS
        or not all(question["is_required"] for question in questions)
    ):
        return

    corrected_form_id = uuid.uuid4()
    connection.execute(
        sa.text("""
            UPDATE feedback_form_versions
            SET status = 'ARCHIVED', updated_at = now()
            WHERE id = :form_id
        """),
        {"form_id": published["id"]},
    )
    connection.execute(
        sa.text("""
            INSERT INTO feedback_form_versions
                (id, version, status, published_at)
            VALUES (:id, 2, 'PUBLISHED', now())
        """),
        {"id": corrected_form_id},
    )
    for question in questions:
        connection.execute(
            sa.text("""
                INSERT INTO feedback_questions
                    (id, form_version_id, question_key, question_type, prompt,
                     is_required, is_active, position, text_limit, metric_key)
                VALUES
                    (:id, :form_id, :question_key, :question_type, :prompt,
                     :is_required, :is_active, :position, :text_limit, :metric_key)
            """),
            {
                **question,
                "id": uuid.uuid4(),
                "form_id": corrected_form_id,
                "is_required": question["metric_key"] == "OVERALL",
            },
        )


def downgrade() -> None:
    connection = op.get_bind()
    corrected = (
        connection.execute(
            sa.text("""
            SELECT id, status
            FROM feedback_form_versions
            WHERE version = 2 AND published_by_user_id IS NULL
        """)
        )
        .mappings()
        .first()
    )
    if corrected is None:
        return
    questions = _questions(connection, corrected["id"])
    is_corrected_default = (
        len(questions) == len(DEFAULT_PROMPTS)
        and {question["prompt"] for question in questions} == DEFAULT_PROMPTS
        and all(
            question["is_required"] == (question["metric_key"] == "OVERALL")
            for question in questions
        )
    )
    if not is_corrected_default:
        return
    if corrected["status"] != "PUBLISHED" or connection.scalar(
        sa.text("""
            SELECT EXISTS (
                SELECT 1 FROM feedback_submissions WHERE form_version_id = :form_id
            )
        """),
        {"form_id": corrected["id"]},
    ):
        raise RuntimeError(
            "Cannot remove the corrected feedback form after it has been used"
        )
    connection.execute(
        sa.text("DELETE FROM feedback_form_versions WHERE id = :form_id"),
        {"form_id": corrected["id"]},
    )
    connection.execute(
        sa.text("""
            UPDATE feedback_form_versions
            SET status = 'PUBLISHED', updated_at = now()
            WHERE version = 1
        """)
    )
