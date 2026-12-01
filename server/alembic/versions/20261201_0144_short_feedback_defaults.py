"""Shorten the original overall feedback form while preserving prior responses."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261201_0144"
down_revision = "20261201_0143"
branch_labels = depends_on = None

ORIGINAL = [
    "How would you rate your overall experience using VMIS?",
    "How easy is it to navigate and find information on VMIS?",
    "How satisfied are you with the features provided by VMIS?",
    "How would you rate the performance and reliability of VMIS?",
    "How useful is VMIS in supporting your volunteering or coordination activities?",
    "What do you like most about VMIS?",
    "What difficulties have you experienced while using VMIS?",
    "What improvements or additional features would you suggest?",
    "Do you have any other comments or suggestions?",
]

QUESTIONS = [
    (1, "How would you rate your experience with VMIS?", True),
    (2, "How easy is VMIS to use?", True),
    (4, "How reliable is VMIS?", True),
    (8, "What could we improve?", False),
]


def upgrade() -> None:
    connection = op.get_bind()
    form = connection.execute(
        sa.text(
            "SELECT id FROM feedback_form_versions WHERE version = 1 AND status = 'PUBLISHED'"
        )
    ).scalar_one_or_none()
    if form is None:
        return
    if connection.execute(
        sa.text("SELECT 1 FROM feedback_form_versions WHERE status = 'DRAFT'")
    ).first():
        return
    rows = (
        connection.execute(
            sa.text(
                "SELECT position, prompt, question_type, question_key, text_limit, metric_key "
                "FROM feedback_questions WHERE form_version_id = :id AND is_active = true "
                "AND is_required = true ORDER BY position"
            ),
            {"id": form},
        )
        .mappings()
        .all()
    )
    total = connection.execute(
        sa.text("SELECT count(*) FROM feedback_questions WHERE form_version_id = :id"),
        {"id": form},
    ).scalar_one()
    if total != 9 or [row["prompt"] for row in rows] != ORIGINAL:
        return

    version = connection.execute(
        sa.text("SELECT max(version) + 1 FROM feedback_form_versions")
    ).scalar_one()
    new_id = uuid.uuid4()
    connection.execute(
        sa.text("UPDATE feedback_form_versions SET status = 'ARCHIVED' WHERE id = :id"),
        {"id": form},
    )
    connection.execute(
        sa.text(
            "INSERT INTO feedback_form_versions (id, version, status, published_at) VALUES (:id, :version, 'PUBLISHED', now())"
        ),
        {"id": new_id, "version": version},
    )
    for position, (old_position, prompt, required) in enumerate(QUESTIONS, 1):
        old = rows[old_position - 1]
        connection.execute(
            sa.text(
                "INSERT INTO feedback_questions "
                "(id, form_version_id, question_key, question_type, prompt, is_required, is_active, position, text_limit, metric_key) "
                "VALUES (:id, :form, :key, :kind, :prompt, :required, true, :position, :limit, :metric)"
            ),
            {
                "id": uuid.uuid4(),
                "form": new_id,
                "key": old["question_key"],
                "kind": old["question_type"],
                "prompt": prompt,
                "required": required,
                "position": position,
                "limit": old["text_limit"],
                "metric": old["metric_key"],
            },
        )


def downgrade() -> None:
    # Published form versions may already have submissions and must remain intact.
    pass
