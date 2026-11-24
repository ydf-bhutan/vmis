"""Remove superseded structures and enforce feedback form-version integrity."""

import sqlalchemy as sa

from alembic import op

revision = "20261121_0114"
down_revision = "20261120_0113"
branch_labels = depends_on = None

ARCHIVES = (
    "legacy_villages",
    "legacy_gewogs",
    "legacy_dzongkhags",
    "legacy_countries",
    "legacy_organizations",
    "legacy_audit_logs",
    "legacy_focus_areas",
    "legacy_gnh_pillars",
    "legacy_sdgs",
)


def upgrade() -> None:
    for table in ARCHIVES:
        # PostgreSQL's default RESTRICT protects objects outside this allowlist.
        op.drop_table(table, if_exists=True)
    for table in ("organizations", "organization_registration_requests"):
        op.drop_column(table, "legacy_address_text")
    for table in ("profile_setup_drafts", "coordinator_application_drafts"):
        op.execute(
            f"""UPDATE {table} SET data = data - 'legacyOrganizationAddress',
                version = version + 1, updated_at = now()
                WHERE data ? 'legacyOrganizationAddress'"""
        )

    op.add_column("feedback_answers", sa.Column("form_version_id", sa.Uuid()))
    op.execute(
        """UPDATE feedback_answers AS answer SET form_version_id = submission.form_version_id
           FROM feedback_submissions AS submission WHERE submission.id = answer.submission_id"""
    )
    op.alter_column("feedback_answers", "form_version_id", nullable=False)
    for parent, column, on_delete in (
        ("submission", "submission_id", "CASCADE"),
        ("question", "question_id", "RESTRICT"),
    ):
        parent_table = {
            "submission": "feedback_submissions",
            "question": "feedback_questions",
        }[parent]
        op.create_unique_constraint(
            f"uq_{parent_table}_id_version", parent_table, ["id", "form_version_id"]
        )
        # Validation fails atomically if a historical answer points to another form.
        op.create_foreign_key(
            f"fk_feedback_answer_{parent}_version",
            "feedback_answers",
            parent_table,
            [column, "form_version_id"],
            ["id", "form_version_id"],
            ondelete=on_delete,
        )
        op.drop_constraint(
            f"feedback_answers_{column}_fkey", "feedback_answers", type_="foreignkey"
        )

    for table, index in (
        ("event_approval_requests", "ix_event_approval_requests_event_id"),
        ("feedback_answers", "ix_feedback_answers_submission_id"),
        ("feedback_questions", "ix_feedback_questions_form_version_id"),
        ("feedback_submissions", "ix_feedback_submissions_user_id"),
        ("organization_coordinator_assignments", "uq_org_assignment_user"),
        ("administrative_area_coordinator_assignments", "uq_area_assignment_user"),
    ):
        op.drop_index(index, table_name=table)
    op.create_index("ix_user_roles_role_user", "user_roles", ["role_id", "user_id"])
    op.create_index(
        "ix_org_memberships_user_status",
        "organization_memberships",
        ["user_id", "status"],
    )
    op.create_index(
        "ix_feedback_submissions_user_submitted",
        "feedback_submissions",
        ["user_id", "submitted_at", "id"],
    )
    op.create_index(
        "ix_org_assignment_target_history",
        "organization_coordinator_assignments",
        ["organization_id", "started_at", "id"],
    )
    op.create_index(
        "ix_area_assignment_target_history",
        "administrative_area_coordinator_assignments",
        ["administrative_area_id", "started_at", "id"],
    )


def downgrade() -> None:
    raise RuntimeError(
        "Restore a pre-cleanup database backup to recover removed structures."
    )
