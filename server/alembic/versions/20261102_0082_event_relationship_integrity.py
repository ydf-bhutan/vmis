"""Retain certificate assets and enforce event participation relationships."""

import sqlalchemy as sa

from alembic import op

revision = "20261102_0082"
down_revision = "20261102_0081"
branch_labels = depends_on = None

REVERSE_INDEXES = (
    ("event_required_skills", "skill_id"),
    ("event_focus_areas", "focus_area_id"),
    ("event_sdgs", "sdg_id"),
    ("event_gnh_pillars", "gnh_pillar_id"),
    ("event_organizations", "organization_id"),
    ("event_dzongkhags", "dzongkhag_id"),
    ("event_files", "file_id"),
    ("event_report_files", "file_id"),
    ("events", "banner_file_id"),
    ("events", "certificate_template_version_id"),
)
REDUNDANT_INDEXES = (
    "event_registrations",
    "event_feedback",
    "event_saved_events",
    "event_reports",
)


def upgrade() -> None:
    op.create_table(
        "event_certificate_template_assets",
        sa.Column("template_version_id", sa.Uuid(), nullable=False),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["template_version_id"],
            ["event_certificate_template_versions.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(["file_id"], ["files.id"], ondelete="RESTRICT"),
        sa.PrimaryKeyConstraint("template_version_id", "file_id"),
    )
    op.create_index(
        "ix_event_certificate_template_assets_file_id",
        "event_certificate_template_assets",
        ["file_id"],
    )
    op.execute(
        sa.text("""
        INSERT INTO event_certificate_template_assets (template_version_id, file_id)
        SELECT DISTINCT template.id, (element->>'file_id')::uuid
        FROM event_certificate_template_versions template
        CROSS JOIN LATERAL jsonb_array_elements(COALESCE(template.layout_json->'elements', '[]'::jsonb)) element
        WHERE element->>'type' = 'image' AND element->>'file_id' IS NOT NULL
    """)
    )
    op.create_foreign_key(
        "fk_event_feedback_registration",
        "event_feedback",
        "event_registrations",
        ["event_id", "volunteer_user_id"],
        ["event_id", "volunteer_user_id"],
        ondelete="CASCADE",
    )
    op.create_check_constraint(
        "ck_event_registrations_attendance_time_order",
        "event_registrations",
        "check_out_at IS NULL OR check_out_at >= check_in_at",
    )
    op.create_index(
        "ix_event_registrations_pending_review",
        "event_registrations",
        ["event_id"],
        postgresql_where=sa.text("attendance_review_required = true"),
    )
    for table, column in REVERSE_INDEXES:
        op.create_index(f"ix_{table}_{column}", table, [column])
    # Each table already has a unique index starting with event_id.
    for table in REDUNDANT_INDEXES:
        op.drop_index(f"ix_{table}_event_id", table_name=table)


def downgrade() -> None:
    for table in REDUNDANT_INDEXES:
        op.create_index(f"ix_{table}_event_id", table, ["event_id"])
    for table, column in reversed(REVERSE_INDEXES):
        op.drop_index(f"ix_{table}_{column}", table_name=table)
    op.drop_index(
        "ix_event_registrations_pending_review", table_name="event_registrations"
    )
    op.drop_constraint(
        "ck_event_registrations_attendance_time_order",
        "event_registrations",
        type_="check",
    )
    op.drop_constraint(
        "fk_event_feedback_registration", "event_feedback", type_="foreignkey"
    )
    op.drop_index(
        "ix_event_certificate_template_assets_file_id",
        table_name="event_certificate_template_assets",
    )
    op.drop_table("event_certificate_template_assets")
