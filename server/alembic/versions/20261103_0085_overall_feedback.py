"""Add versioned overall VMIS feedback forms, submissions and permissions."""

import uuid

import sqlalchemy as sa

from alembic import op

revision = "20261103_0085"
down_revision = "20261103_0084"
branch_labels = depends_on = None

DEFAULT_QUESTIONS = [
    (
        "RATING",
        "How would you rate your overall experience using VMIS?",
        None,
        "OVERALL",
    ),
    (
        "RATING",
        "How easy is it to navigate and find information on VMIS?",
        None,
        "USABILITY",
    ),
    (
        "RATING",
        "How satisfied are you with the features provided by VMIS?",
        None,
        "FEATURES",
    ),
    (
        "RATING",
        "How would you rate the performance and reliability of VMIS?",
        None,
        "PERFORMANCE",
    ),
    (
        "RATING",
        "How useful is VMIS in supporting your volunteering or coordination activities?",
        None,
        "USEFULNESS",
    ),
    ("TEXT", "What do you like most about VMIS?", 2000, None),
    ("TEXT", "What difficulties have you experienced while using VMIS?", 2000, None),
    ("TEXT", "What improvements or additional features would you suggest?", 2000, None),
    ("TEXT", "Do you have any other comments or suggestions?", 2000, None),
]

PERMISSIONS = (
    (
        "feedback.submit",
        "Submit overall feedback",
        "View the published VMIS feedback form and submit own responses.",
        "standard",
    ),
    (
        "feedback.view",
        "View overall feedback",
        "View feedback submissions, written responses and analytics.",
        "sensitive",
    ),
    (
        "feedback.export",
        "Export overall feedback",
        "Export raw overall feedback and user details.",
        "sensitive",
    ),
    (
        "feedback.settings.manage",
        "Manage overall feedback settings",
        "Edit and publish versioned overall feedback questions.",
        "sensitive",
    ),
)


def upgrade() -> None:
    op.create_table(
        "feedback_form_versions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("version", sa.Integer(), nullable=False, unique=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column(
            "published_by_user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
        ),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("version > 0", name="ck_feedback_form_versions_positive"),
        sa.CheckConstraint(
            "status IN ('DRAFT','PUBLISHED','ARCHIVED')",
            name="ck_feedback_form_versions_status",
        ),
        sa.CheckConstraint(
            "(status = 'PUBLISHED' AND published_at IS NOT NULL) OR status <> 'PUBLISHED'",
            name="ck_feedback_form_versions_published_at",
        ),
    )
    op.create_index(
        "uq_feedback_form_versions_published",
        "feedback_form_versions",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'PUBLISHED'"),
    )
    op.create_index(
        "uq_feedback_form_versions_draft",
        "feedback_form_versions",
        ["status"],
        unique=True,
        postgresql_where=sa.text("status = 'DRAFT'"),
    )
    op.create_table(
        "feedback_questions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "form_version_id",
            sa.Uuid(),
            sa.ForeignKey("feedback_form_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("question_key", sa.Uuid(), nullable=False),
        sa.Column("question_type", sa.String(20), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("is_required", sa.Boolean(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.Column("text_limit", sa.Integer()),
        sa.Column("metric_key", sa.String(30)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "form_version_id", "question_key", name="uq_feedback_questions_version_key"
        ),
        sa.UniqueConstraint(
            "form_version_id", "position", name="uq_feedback_questions_position"
        ),
        sa.CheckConstraint(
            "question_type IN ('RATING','TEXT')", name="ck_feedback_questions_type"
        ),
        sa.CheckConstraint(
            "length(btrim(prompt)) BETWEEN 1 AND 500",
            name="ck_feedback_questions_prompt",
        ),
        sa.CheckConstraint("position > 0", name="ck_feedback_questions_position"),
        sa.CheckConstraint(
            "(question_type = 'TEXT' AND text_limit BETWEEN 50 AND 5000 AND metric_key IS NULL) OR (question_type = 'RATING' AND text_limit IS NULL)",
            name="ck_feedback_questions_configuration",
        ),
        sa.CheckConstraint(
            "metric_key IS NULL OR metric_key IN ('OVERALL','USABILITY','FEATURES','PERFORMANCE','USEFULNESS')",
            name="ck_feedback_questions_metric",
        ),
    )
    op.create_index(
        "ix_feedback_questions_form_version_id",
        "feedback_questions",
        ["form_version_id"],
    )
    op.create_index("ix_feedback_questions_key", "feedback_questions", ["question_key"])
    op.create_table(
        "feedback_submissions",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Uuid(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "form_version_id",
            sa.Uuid(),
            sa.ForeignKey("feedback_form_versions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("role_code", sa.String(40), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "user_id", "request_id", name="uq_feedback_submissions_request"
        ),
        sa.CheckConstraint(
            "role_code IN ('VOLUNTEER','CLUSTER_COORDINATOR','DZONGKHAG_COORDINATOR')",
            name="ck_feedback_submissions_role",
        ),
    )
    op.create_index(
        "ix_feedback_submissions_user_id", "feedback_submissions", ["user_id"]
    )
    op.create_index(
        "ix_feedback_submissions_form_version_id",
        "feedback_submissions",
        ["form_version_id"],
    )
    op.create_index(
        "ix_feedback_submissions_submitted",
        "feedback_submissions",
        ["submitted_at", "id"],
    )
    op.create_index(
        "ix_feedback_submissions_role_submitted",
        "feedback_submissions",
        ["role_code", "submitted_at"],
    )
    op.create_table(
        "feedback_answers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "submission_id",
            sa.Uuid(),
            sa.ForeignKey("feedback_submissions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "question_id",
            sa.Uuid(),
            sa.ForeignKey("feedback_questions.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("rating_value", sa.Integer()),
        sa.Column("text_value", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "submission_id", "question_id", name="uq_feedback_answers_question"
        ),
        sa.CheckConstraint(
            "(rating_value BETWEEN 1 AND 5 AND text_value IS NULL) OR (rating_value IS NULL AND text_value IS NOT NULL AND length(btrim(text_value)) > 0)",
            name="ck_feedback_answers_value",
        ),
    )
    op.create_index(
        "ix_feedback_answers_submission_id", "feedback_answers", ["submission_id"]
    )
    op.create_index(
        "ix_feedback_answers_question_id", "feedback_answers", ["question_id"]
    )

    connection = op.get_bind()
    form_id = uuid.uuid4()
    connection.execute(
        sa.text(
            "INSERT INTO feedback_form_versions (id, version, status, published_at) VALUES (:id, 1, 'PUBLISHED', now())"
        ),
        {"id": form_id},
    )
    for position, (kind, prompt, text_limit, metric_key) in enumerate(
        DEFAULT_QUESTIONS, 1
    ):
        connection.execute(
            sa.text("""
                INSERT INTO feedback_questions
                    (id, form_version_id, question_key, question_type, prompt, is_required, is_active, position, text_limit, metric_key)
                VALUES (:id, :form_id, :question_key, :kind, :prompt, true, true, :position, :text_limit, :metric_key)
            """),
            {
                "id": uuid.uuid4(),
                "form_id": form_id,
                "question_key": uuid.uuid4(),
                "kind": kind,
                "prompt": prompt,
                "position": position,
                "text_limit": text_limit,
                "metric_key": metric_key,
            },
        )
    for code, name, description, _risk in PERMISSIONS:
        connection.execute(
            sa.text("""
                INSERT INTO permissions (id, code, name, description, category, module, is_active)
                VALUES (:id, :code, :name, :description, 'Communication', 'feedback', true)
                ON CONFLICT (code) DO UPDATE SET name = EXCLUDED.name, description = EXCLUDED.description,
                    category = EXCLUDED.category, module = EXCLUDED.module, is_active = true
            """),
            {
                "id": uuid.uuid4(),
                "code": code,
                "name": name,
                "description": description,
            },
        )
    connection.execute(
        sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code = 'ADMIN' AND p.code IN ('feedback.view','feedback.export','feedback.settings.manage')
        ON CONFLICT DO NOTHING
    """)
    )
    connection.execute(
        sa.text("""
        INSERT INTO role_permissions (role_id, permission_id)
        SELECT r.id, p.id FROM roles r CROSS JOIN permissions p
        WHERE r.code IN ('VOLUNTEER','CLUSTER_COORDINATOR','DZONGKHAG_COORDINATOR') AND p.code = 'feedback.submit'
        ON CONFLICT DO NOTHING
    """)
    )


def downgrade() -> None:
    connection = op.get_bind()
    if connection.scalar(sa.text("SELECT EXISTS (SELECT 1 FROM feedback_submissions)")):
        raise RuntimeError("Cannot discard historical overall feedback submissions")
    op.drop_table("feedback_answers")
    op.drop_table("feedback_submissions")
    op.drop_table("feedback_questions")
    op.drop_table("feedback_form_versions")
    op.execute(
        "DELETE FROM role_permissions WHERE permission_id IN (SELECT id FROM permissions WHERE code LIKE 'feedback.%')"
    )
    op.execute("DELETE FROM permissions WHERE code LIKE 'feedback.%'")
