"""Shorten the untouched default system feedback form."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261213_0152"
down_revision = "20261213_0151"
branch_labels = depends_on = None

DEFAULTS = [
    ("How would you rate your overall experience using VMIS?", "RATING", "OVERALL"),
    ("How easy is it to navigate and find information on VMIS?", "RATING", "USABILITY"),
    ("How satisfied are you with the features provided by VMIS?", "RATING", "FEATURES"),
    (
        "How would you rate the performance and reliability of VMIS?",
        "RATING",
        "PERFORMANCE",
    ),
    (
        "How useful is VMIS in supporting your volunteering or coordination activities?",
        "RATING",
        "USEFULNESS",
    ),
    ("What do you like most about VMIS?", "TEXT", None),
    ("What difficulties have you experienced while using VMIS?", "TEXT", None),
    ("What improvements or additional features would you suggest?", "TEXT", None),
    ("Do you have any other comments or suggestions?", "TEXT", None),
]


def upgrade() -> None:
    connection = op.get_bind()
    forms = (
        connection.execute(
            sa.text(
                "SELECT id, status FROM feedback_form_versions WHERE status IN ('PUBLISHED', 'DRAFT') FOR UPDATE"
            )
        )
        .mappings()
        .all()
    )
    if len(forms) != 1 or forms[0]["status"] != "PUBLISHED":
        return
    form_id = forms[0]["id"]
    rows = (
        connection.execute(
            sa.text("""
            SELECT question_key, question_type, prompt, is_required, is_active,
                   position, text_limit, metric_key, config
            FROM feedback_questions WHERE form_version_id = :form_id ORDER BY position
        """),
            {"form_id": form_id},
        )
        .mappings()
        .all()
    )
    if len(rows) != len(DEFAULTS):
        return
    for index, (row, (prompt, kind, metric)) in enumerate(
        zip(rows, DEFAULTS, strict=True)
    ):
        expected_config = {"rating_style": "FACES"} if index == 0 else {}
        if (
            (row["prompt"], row["question_type"], row["metric_key"])
            != (prompt, kind, metric)
            or not row["is_active"]
            or row["is_required"] != (index == 0)
            or row["position"] != index + 1
            or (row["config"] or {}) != expected_config
            or row["text_limit"] != (2000 if kind == "TEXT" else None)
        ):
            return

    version = connection.scalar(
        sa.text("SELECT max(version) + 1 FROM feedback_form_versions")
    )
    new_form_id = uuid.uuid4()
    connection.execute(
        sa.text("UPDATE feedback_form_versions SET status = 'ARCHIVED' WHERE id = :id"),
        {"id": form_id},
    )
    connection.execute(
        sa.text(
            "INSERT INTO feedback_form_versions (id, version, status, published_at) VALUES (:id, :version, 'PUBLISHED', now())"
        ),
        {"id": new_form_id, "version": version},
    )
    for position, row in enumerate((rows[0], rows[1], rows[7]), 1):
        connection.execute(
            sa.text("""
                INSERT INTO feedback_questions
                    (id, form_version_id, question_key, question_type, prompt,
                     is_required, is_active, position, text_limit, metric_key, config)
                SELECT :id, :new_form_id, question_key, question_type, prompt,
                       is_required, is_active, :position, text_limit, metric_key, config
                FROM feedback_questions
                WHERE form_version_id = :old_form_id AND question_key = :question_key
            """),
            {
                "id": uuid.uuid4(),
                "new_form_id": new_form_id,
                "old_form_id": form_id,
                "question_key": row["question_key"],
                "position": position,
            },
        )


def downgrade() -> None:
    # Published forms and their responses remain available as history.
    pass
